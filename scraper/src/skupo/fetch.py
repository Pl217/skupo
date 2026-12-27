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
    from collections.abc import Iterable, Iterator
    from http.client import HTTPMessage
    from typing import IO

AGENT = "skupo-nis/0.1 (bot-contact@develope.rs)"
_MAX_BYTES = 90_000_000
_TIMEOUT = 45
# Where sites made with Next.js keep their scripts. The names change with every update of a site.
_SCRIPT = re.compile(r"static/chunks/[\w.~-]+\.js")
_MOST_SCRIPTS = 80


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


def _rules(url: str) -> RobotFileParser:
    parts = urlsplit(url)
    rules = RobotFileParser()
    try:
        text = _get(f"https://{parts.netloc}/robots.txt").decode("utf-8", "replace")
    except HTTPError as error:
        if error.code >= HTTPStatus.INTERNAL_SERVER_ERROR:
            raise
        text = ""  # no robots.txt: nothing is off limits
    rules.parse(text.splitlines())
    return rules


def _get_allowed(url: str, rules: RobotFileParser) -> bytes:
    if not rules.can_fetch(AGENT, url):
        raise FetchError(f"robots.txt does not allow {url}")
    return _get(url)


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
        return _get_allowed(url, _rules(url))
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


def _scripts(url: str) -> Iterator[bytes]:
    """Open the scripts that a page names, and then those that they name.

    Yields:
        The scripts, one by one.
    """
    rules = _rules(url)
    names = dict.fromkeys(_SCRIPT.findall(_get_allowed(url, rules).decode("utf-8", "replace")))
    opened = 0
    while len(names) > opened and opened < _MOST_SCRIPTS:
        script = _get_allowed(urljoin(url, f"/_next/{[*names][opened]}"), rules)
        yield script
        names |= dict.fromkeys(_SCRIPT.findall(script.decode("utf-8", "replace")))
        opened += 1


def fetch_script(url: str, part: str) -> bytes:
    """Download the script that holds the menu of a page. It is only read, never run.

    Returns:
        The first script that contains `part`.

    Raises:
        FetchError: If none of them does, or if the site refuses or fails.
    """
    try:
        found = next((script for script in _scripts(url) if part.encode() in script), None)
    except (OSError, HTTPException) as error:
        raise FetchError(f"{url}: {error}") from error
    if found is None:
        raise FetchError(f"no script of {url} contains {part!r}")
    return found
