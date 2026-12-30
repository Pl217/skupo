"""Download a menu, politely and only from the address it is listed under."""

import html
import re
import urllib.request
from email.message import Message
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

    type Get = Callable[[str], bytes]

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
_PART = 1_900_000  # it cuts replies off at 4 MB, and at 2 MB from a home
_HOME_CREDITS = 10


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


def directly(url: str) -> bytes:
    """Download from this computer.

    Returns:
        The body as it was sent.
    """
    _host(url)
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})  # noqa: S310 - https only, checked above
    return _small(url, _open(request, _SameSite, _TIMEOUT))


class ScrapeDo:
    """Opens sites from Serbia through Scrape.do, each address only once.

    Only for places whose owner agreed. It costs 1 credit per download from a data center, and 10
    from a home, which fewer sites refuse. `credits` counts them.
    """

    def __init__(self, key: str, *, from_home: bool) -> None:
        """Keep the key, and where to open the sites from."""
        self._key = key
        self._from_home = from_home
        self._opened: dict[str, bytes | None] = {}
        self.credits = 0

    def __call__(self, url: str) -> bytes:
        """Download one page or file.

        Returns:
            The body as it was sent. When the site does not have it, the error is the same as from
            `directly`.
        """
        if url not in self._opened:
            self._opened[url] = self._whole(url)
        body = self._opened[url]
        if body is None:
            gone = HTTPError(url, HTTPStatus.NOT_FOUND, "Not Found", Message(), None)
            gone.close()  # like those of `_open`
            raise gone
        return body

    def _whole(self, url: str) -> bytes | None:
        # Scrape.do cuts off large files. PDFs can be, and files can be asked for in parts. A site
        # that ignores this sends all of it: then the first part has another size.
        if not urlsplit(url).path.lower().endswith(".pdf"):
            return self._part(url, {})
        body = b""
        while True:
            part = self._part(url, {"Range": f"bytes={len(body)}-{len(body) + _PART - 1}"})
            if part is None:
                return None
            body = _small(url, body + part)
            self._refuse_key(url, body)  # it could be spread over two parts
            if len(part) != _PART:
                return body

    def _part(self, url: str, headers: dict[str, str]) -> bytes | None:
        """Download a page, or a part of a file.

        The key is part of the address, and our messages end up in public issues. So no error of
        this request may get out: each is replaced by one that names only the menu.

        Returns:
            The body, or nothing when the site does not have it.

        Raises:
            FetchError: If the site cannot be opened, or if the key does not work.
        """
        _host(url)
        options = {
            "token": self._key,
            "url": url,
            "super": "true" if self._from_home else "false",
            "geoCode": "rs",
            "customHeaders": "true",  # the site sees our own name
            "disableRedirection": "true",
        }
        request = urllib.request.Request(  # noqa: S310 - https only, see above
            f"{_SCRAPE_DO}?{urlencode(options)}", headers={"User-Agent": AGENT, **headers}
        )
        price = _HOME_CREDITS if self._from_home else 1
        try:
            body = _small(url, _open(request, _NoRedirect, _SCRAPE_DO_TIMEOUT))
        except HTTPError as error:
            status = error.code
        except (OSError, HTTPException) as error:
            raise FetchError(f"{url}: no answer from Scrape.do ({type(error).__name__})") from None
        else:
            self.credits += price
            self._refuse_key(url, body)
            return body
        if status == HTTPStatus.NOT_FOUND:
            self.credits += price
            return None
        raise FetchError(f"{url}: Scrape.do answered with status {status}")

    def _refuse_key(self, url: str, body: bytes) -> None:
        if any(text.encode() in body for text in (self._key, quote_plus(self._key))):
            raise FetchError(f"{url}: Scrape.do sent the key back")  # it could end up in a menu


def _rules(url: str, get: Get) -> RobotFileParser:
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


def _get_allowed(url: str, rules: RobotFileParser, get: Get) -> bytes:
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


def fetch(url: str, get: Get = directly) -> bytes:
    """Download one page or file, if the site's robots.txt allows it.

    `get` opens the site: `directly`, or a `ScrapeDo`.

    Returns:
        The body as it was sent.

    Raises:
        FetchError: If the site refuses, fails, or leads somewhere else.
    """
    try:
        return _get_allowed(url, _rules(url, get), get)
    except (OSError, HTTPException) as error:  # a cut-off reply is only the second
        raise FetchError(f"{url}: {error}") from error


def fetch_linked(
    url: str, links: Iterable[str], host: str | None = None, get: Get = directly
) -> list[bytes]:
    """Download the files of a menu that a page links to or shows.

    Each is the first address on the page that contains the part in `links`: some places give a
    new menu a new address. They must be on the same site, or on `host`.

    Returns:
        The files in the order of `links`.
    """
    page = fetch(url, get)
    return [fetch(_linked(page, url, link, host), get) for link in links]


def _scripts(url: str, get: Get) -> Iterator[bytes]:
    """Open the scripts that a page names, and then those that they name.

    Yields:
        The scripts, one by one.
    """
    rules = _rules(url, get)
    page = _get_allowed(url, rules, get).decode("utf-8", "replace")
    names = dict.fromkeys(_SCRIPT.findall(page))
    opened = 0
    while len(names) > opened and opened < _MOST_SCRIPTS:
        script = _get_allowed(urljoin(url, f"/_next/{[*names][opened]}"), rules, get)
        yield script
        names |= dict.fromkeys(_SCRIPT.findall(script.decode("utf-8", "replace")))
        opened += 1


def fetch_script(url: str, part: str, get: Get = directly) -> bytes:
    """Download the script that holds the menu of a page. It is only read, never run.

    Returns:
        The first script that contains `part`.

    Raises:
        FetchError: If none of them does, or if the site refuses or fails.
    """
    try:
        found = next((script for script in _scripts(url, get) if part.encode() in script), None)
    except (OSError, HTTPException) as error:
        raise FetchError(f"{url}: {error}") from error
    if found is None:
        raise FetchError(f"no script of {url} contains {part!r}")
    return found
