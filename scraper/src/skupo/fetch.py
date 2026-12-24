"""Download a menu, politely and only from the address it is listed under."""

import html
import re
import urllib.request
from http import HTTPStatus
from http.client import HTTPException
from typing import TYPE_CHECKING, override
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

if TYPE_CHECKING:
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


def _linked(page: bytes, url: str, link: str) -> str:
    for hit in re.finditer(r'href="([^"]+)"', page.decode("utf-8", "replace")):
        target = urljoin(url, html.unescape(hit[1]))
        if link in target:
            if _host(target) != _host(url):
                raise FetchError(f"{url} links to a menu on another site: {target}")
            return target
    raise FetchError(f"{url} has no link with {link!r}")


def fetch(url: str, link: str | None = None) -> bytes:
    """Download one menu, if the site's robots.txt allows it.

    With `link`, the menu is the first address on the page at `url` that contains it: some places
    give their PDF a new name with every change.

    Returns:
        The page or PDF as it was sent.

    Raises:
        FetchError: If the site refuses, fails, or leads somewhere else.
    """
    try:
        if not _allowed(url):
            raise FetchError(f"robots.txt does not allow {url}")
        page = _get(url)
        return page if link is None else fetch(_linked(page, url, link))
    except (OSError, HTTPException) as error:  # a cut-off reply is only the second
        raise FetchError(f"{url}: {error}") from error
