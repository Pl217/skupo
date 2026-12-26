"""Download a menu, politely and only from the address it is listed under."""

import html
import re
import urllib.request
from http import HTTPStatus
from http.client import HTTPException
from typing import TYPE_CHECKING, override
from urllib.error import HTTPError
from urllib.parse import quote, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

if TYPE_CHECKING:
    from collections.abc import Iterable
    from http.client import HTTPMessage
    from typing import IO

AGENT = "skupo-nis/0.1 (bot-contact@develope.rs)"
_MAX_BYTES = 90_000_000
_TIMEOUT = 45


class FetchError(Exception):
    """A menu that could not or must not be downloaded."""


def _host(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname is None:
        raise FetchError(f"not an https address: {url}")
    return parts.hostname.removeprefix("www.")


class _SameSite(urllib.request.HTTPRedirectHandler):
    """Refuses to be sent to another site, for example after a domain was taken over."""

    @override
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> urllib.request.Request | None:
        if _host(newurl) != _host(req.full_url):
            raise FetchError(f"{req.full_url} now leads to another site: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _get(url: str) -> bytes:
    _host(url)
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})  # noqa: S310 - https only, checked above
    try:
        with urllib.request.build_opener(_SameSite).open(request, timeout=_TIMEOUT) as reply:
            body = reply.read(_MAX_BYTES + 1)
    except HTTPError as error:
        error.close()  # it holds the connection
        raise
    if not isinstance(body, bytes):
        raise TypeError(f"{url} sent no bytes")
    if len(body) > _MAX_BYTES:
        raise FetchError(f"{url} is too large")
    return body


def _allowed(url: str) -> bool:
    parts = urlsplit(url)
    rules = RobotFileParser()
    try:
        text = _get(f"https://{parts.netloc}/robots.txt").decode("utf-8", "replace")
    except HTTPError as error:
        if error.code >= HTTPStatus.INTERNAL_SERVER_ERROR:
            raise
        text = ""  # no robots.txt: nothing is off limits
    rules.parse(text.splitlines())
    return rules.can_fetch(AGENT, url)


def _linked(page: bytes, url: str, link: str, host: str | None) -> str:
    for hit in re.finditer(r'(?:href|src)="([^"]+)"', page.decode("utf-8", "replace")):
        target = urljoin(url, html.unescape(hit[1]))
        if link in target:
            if _host(target) != (host or _host(url)):
                raise FetchError(f"{url} links to a menu on another site: {target}")
            return quote(target, safe="%/:?&=#+,;@!$~*()'[]")  # some have spaces
    raise FetchError(f"{url} has no link with {link!r}")


def fetch(url: str) -> bytes:
    """Download one page or file, if the site's robots.txt allows it.

    Returns:
        The body as it was sent.

    Raises:
        FetchError: If the site refuses, fails, or leads somewhere else.
    """
    try:
        if not _allowed(url):
            raise FetchError(f"robots.txt does not allow {url}")
        return _get(url)
    except (OSError, HTTPException) as error:  # a cut-off reply is only the second
        raise FetchError(f"{url}: {error}") from error


def fetch_linked(url: str, links: Iterable[str], host: str | None = None) -> list[bytes]:
    """Download the files of a menu that a page links to or shows.

    Each is the first address on the page that contains the part in `links`: some places give a
    new menu a new address. They must be on the same site, or on `host`.

    Returns:
        The files in the order of `links`.
    """
    page = fetch(url)
    return [fetch(_linked(page, url, link, host)) for link in links]
