"""Download a menu, politely and only from the address it is listed under."""

import html
import re
import urllib.request
from email.message import Message
from functools import partial
from http import HTTPStatus
from http.client import HTTPException
from typing import TYPE_CHECKING, override
from urllib.error import HTTPError
from urllib.parse import quote, quote_plus, urlencode, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from http.client import HTTPMessage
    from typing import IO

AGENT = "skupo-nis/0.1 (bot-contact@develope.rs)"
_MAX_BYTES = 90_000_000
_TIMEOUT = 45
# Where sites made with Next.js keep their scripts. The names change with every update of a site.
_SCRIPT = re.compile(r"static/chunks/[\w.~-]+\.js")
_MOST_SCRIPTS = 80
# Opens a site from an address in Serbia. For the few sites that refuse GitHub although their owner
# allowed us to read them.
_SCRAPE_DO = "https://api.scrape.do/"
_SCRAPE_DO_TIMEOUT = 90  # it gives up after 60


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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Follows nothing: the answer is then an error with the status of the redirect."""

    @override
    def redirect_request(self, *_: object, **__: object) -> None:
        return None


def _open(
    request: urllib.request.Request, redirects: type[urllib.request.BaseHandler], timeout: int
) -> bytes:
    try:
        with urllib.request.build_opener(redirects).open(request, timeout=timeout) as reply:
            body = reply.read(_MAX_BYTES + 1)
    except HTTPError as error:
        error.close()  # it holds the connection
        raise
    if not isinstance(body, bytes):
        raise TypeError("the site sent no bytes")
    return body


def _small(url: str, body: bytes) -> bytes:
    if len(body) > _MAX_BYTES:
        raise FetchError(f"{url} is too large")
    return body


def _get(url: str) -> bytes:
    _host(url)
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})  # noqa: S310 - https only, checked above
    return _small(url, _open(request, _SameSite, _TIMEOUT))


def _get_through_scrape_do(url: str, key: str) -> bytes:
    # The key is part of the address, and our messages end up in public issues. So no error of
    # this request may get out: each is replaced by one that names only the menu.
    _host(url)
    options = {
        "token": key,
        "url": url,
        "super": "true",  # from a home, not from a data center
        "geoCode": "rs",
        "customHeaders": "true",  # the site sees our own name
        "disableRedirection": "true",
    }
    request = urllib.request.Request(  # noqa: S310 - https only, see above
        f"{_SCRAPE_DO}?{urlencode(options)}", headers={"User-Agent": AGENT}
    )
    try:
        body = _small(url, _open(request, _NoRedirect, _SCRAPE_DO_TIMEOUT))
    except HTTPError as error:
        status = error.code
    except (OSError, HTTPException) as error:
        raise FetchError(f"{url}: no answer from Scrape.do ({type(error).__name__})") from None
    else:
        if any(text.encode() in body for text in (key, quote_plus(key))):
            raise FetchError(f"{url}: Scrape.do sent the key back")  # it could end up in a menu
        return body
    if status == HTTPStatus.NOT_FOUND:
        gone = HTTPError(url, status, "Not Found", Message(), None)
        gone.close()  # like those of `_open`
        raise gone
    raise FetchError(f"{url}: Scrape.do answered with status {status}")


def _rules(url: str, get: Callable[[str], bytes] = _get) -> RobotFileParser:
    parts = urlsplit(url)
    rules = RobotFileParser()
    try:
        text = get(f"https://{parts.netloc}/robots.txt").decode("utf-8", "replace")
    except HTTPError as error:
        if error.code >= HTTPStatus.INTERNAL_SERVER_ERROR:
            raise
        text = ""  # no robots.txt: nothing is off limits
    rules.parse(text.splitlines())
    return rules


def _get_allowed(url: str, rules: RobotFileParser, get: Callable[[str], bytes] = _get) -> bytes:
    if not rules.can_fetch(AGENT, url):
        raise FetchError(f"robots.txt does not allow {url}")
    return get(url)


def _linked(page: bytes, url: str, link: str, host: str | None) -> str:
    for hit in re.finditer(r'(?:href|src)="([^"]+)"', page.decode("utf-8", "replace")):
        target = urljoin(url, html.unescape(hit[1]))
        if link in target:
            if _host(target) != (host or _host(url)):
                raise FetchError(f"{url} links to a menu on another site: {target}")
            return quote(target, safe="%/:?&=#+,;@!$~*()'[]")  # some have spaces
    raise FetchError(f"{url} has no link with {link!r}")


def fetch(url: str, scrape_do_key: str = "") -> bytes:
    """Download one page or file, if the site's robots.txt allows it.

    With `scrape_do_key`, the site is opened through Scrape.do. Only for a place whose owner agreed.

    Returns:
        The body as it was sent.

    Raises:
        FetchError: If the site refuses, fails, or leads somewhere else.
    """
    get = partial(_get_through_scrape_do, key=scrape_do_key) if scrape_do_key else _get
    try:
        return _get_allowed(url, _rules(url, get), get)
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
