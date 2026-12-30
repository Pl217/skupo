import io
import traceback
import urllib.request
from email.message import Message
from http import HTTPStatus
from http.client import HTTPMessage, IncompleteRead, InvalidURL
from typing import TYPE_CHECKING
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl

import pytest

from skupo import fetch as module
from skupo.fetch import AGENT, FetchError, ScrapeDo, directly, fetch, fetch_linked, fetch_script

if TYPE_CHECKING:
    from collections.abc import Callable

_MENU = "https://a.rs/meni"
_ROBOTS = "https://a.rs/robots.txt"


class _Web:
    """Stands in for the internet: a body, or the status of an error, by address."""

    def __init__(self, pages: dict[str, bytes | HTTPStatus]) -> None:
        self.pages = pages
        self.agents: set[str | None] = set()

    def open(self, request: urllib.request.Request, *, timeout: int) -> io.BytesIO:
        assert timeout > 0
        self.agents.add(request.get_header("User-agent"))
        page = self.pages[request.full_url]
        if isinstance(page, HTTPStatus):
            raise HTTPError(request.full_url, page, page.phrase, Message(), None)
        return io.BytesIO(page)


type _Serve = Callable[[dict[str, bytes | HTTPStatus]], _Web]


@pytest.fixture
def serve(monkeypatch: pytest.MonkeyPatch) -> _Serve:
    def start(pages: dict[str, bytes | HTTPStatus]) -> _Web:
        web = _Web(pages)
        monkeypatch.setattr(urllib.request, "build_opener", lambda *_handlers: web)
        return web

    return start


@pytest.mark.parametrize("robots", [b"User-agent: *\nDisallow: /admin", HTTPStatus.NOT_FOUND])
def test_an_allowed_menu_is_downloaded_under_our_own_name(
    serve: _Serve, robots: bytes | HTTPStatus
) -> None:
    web = serve({_ROBOTS: robots, _MENU: b"menu"})

    assert fetch(_MENU) == b"menu"
    assert web.agents == {AGENT}


def test_robots_txt_is_obeyed(serve: _Serve) -> None:
    serve({_ROBOTS: b"User-agent: *\nDisallow: /", _MENU: b"menu"})

    with pytest.raises(FetchError, match=r"robots\.txt does not allow"):
        fetch(_MENU)


@pytest.mark.parametrize(
    "pages",
    [
        {_ROBOTS: HTTPStatus.SERVICE_UNAVAILABLE, _MENU: b"menu"},
        {_ROBOTS: b"", _MENU: HTTPStatus.NOT_FOUND},
    ],
)
def test_a_failing_site_is_reported(serve: _Serve, pages: dict[str, bytes | HTTPStatus]) -> None:
    serve(pages)

    with pytest.raises(FetchError, match="HTTP Error"):
        fetch(_MENU)


def test_a_download_that_breaks_off_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    class Opener:
        def open(self, _request: object, *, timeout: int) -> io.BytesIO:
            raise IncompleteRead(b"half", timeout)

    monkeypatch.setattr(urllib.request, "build_opener", lambda *_handlers: Opener())

    with pytest.raises(FetchError, match="IncompleteRead"):
        fetch(_MENU)


def test_menus_with_a_changing_address_are_found_by_their_links(serve: _Serve) -> None:
    page = (
        b'<img src="/pice-3.png"><a href="/o-nama">O nama</a>'
        b'<a class="b" href="files/meni-2026.pdf?a=1&amp;b=2">Meni</a>'
    )
    serve(
        {
            _ROBOTS: b"",
            _MENU: page,
            "https://a.rs/files/meni-2026.pdf?a=1&b=2": b"menu",
            "https://a.rs/pice-3.png": b"drinks",
        }
    )

    assert fetch_linked(_MENU, ["/meni-", "/pice-"]) == [b"menu", b"drinks"]


def test_the_address_of_a_file_can_have_spaces(serve: _Serve) -> None:
    pages = {
        _ROBOTS: b"",
        _MENU: b'<a href="media/VINO - KARTA%281%29(2).pdf">Vino</a>',
        "https://a.rs/media/VINO%20-%20KARTA%281%29(2).pdf": b"menu",
    }
    serve({**pages})

    assert fetch_linked(_MENU, ["VINO - "]) == [b"menu"]


def test_a_menu_can_be_on_another_site_that_is_known(serve: _Serve) -> None:
    pages = {
        _ROBOTS: b"",
        _MENU: b'<a href="https://files.example/x.pdf">Meni</a>',
        "https://files.example/robots.txt": b"",
        "https://files.example/x.pdf": b"menu",
    }
    serve({**pages})

    assert fetch_linked(_MENU, [".pdf"], "files.example") == [b"menu"]


@pytest.mark.parametrize(
    ("page", "message"),
    [
        (b'<a href="/o-nama">O nama</a>', "has no link with 'meni-'"),
        (b'<a href="https://casino.example/meni-1.pdf">Meni</a>', "on another site"),
    ],
)
def test_a_link_to_the_menu_must_exist_on_the_same_site(
    serve: _Serve, page: bytes, message: str
) -> None:
    serve({_ROBOTS: b"", _MENU: page})

    with pytest.raises(FetchError, match=message):
        fetch_linked(_MENU, ["meni-"])


def test_a_huge_file_is_refused(serve: _Serve, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "_MAX_BYTES", 10)
    serve({_ROBOTS: b"", _MENU: b"x" * 11})

    with pytest.raises(FetchError, match="too large"):
        fetch(_MENU)


def test_a_reply_that_is_not_bytes_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    class Opener:
        def open(self, _request: object, *, timeout: int) -> io.StringIO:
            return io.StringIO("x" * timeout)

    monkeypatch.setattr(urllib.request, "build_opener", lambda *_handlers: Opener())

    with pytest.raises(TypeError, match="sent no bytes"):
        fetch(_MENU)


def test_only_https_is_opened() -> None:
    with pytest.raises(FetchError, match="not an https address"):
        directly("file:///etc/passwd")


def _redirect(target: str) -> urllib.request.Request | None:
    request = urllib.request.Request(_MENU)
    return module._SameSite().redirect_request(
        request, io.BytesIO(), HTTPStatus.FOUND, "Found", HTTPMessage(), target
    )


def test_redirects_stay_on_the_same_site() -> None:
    moved = _redirect("https://www.a.rs/jelovnik")

    assert moved is not None
    assert moved.full_url == "https://www.a.rs/jelovnik"
    with pytest.raises(FetchError, match="now leads to another site"):
        _redirect("https://casino.example/")


_CHUNKS = "https://a.rs/_next/static/chunks"


def test_a_menu_in_a_script_is_found_through_the_other_scripts(serve: _Serve) -> None:
    serve(
        {
            _ROBOTS: b"",
            _MENU: b'<script src="/_next/static/chunks/1a.js"></script>',
            f"{_CHUNKS}/1a.js": b'load(["static/chunks/1a.js","static/chunks/2-b.js"])',
            f"{_CHUNKS}/2-b.js": b'[{id:"soup",price:350}]',
        }
    )

    assert fetch_script(_MENU, '{id:"soup"') == b'[{id:"soup",price:350}]'
    with pytest.raises(FetchError, match=r"no script of .* contains 'pizza'"):
        fetch_script(_MENU, "pizza")


@pytest.mark.parametrize(
    ("robots", "message"),
    [(b"User-agent: *\nDisallow: /_next/", r"robots\.txt does not allow"), (b"", "HTTP Error")],
)
def test_a_script_is_refused_or_fails_like_a_page(
    serve: _Serve, robots: bytes, message: str
) -> None:
    script = f"{_CHUNKS}/1a.js"
    page = f'<script src="{script}"></script>'.encode()
    serve({_ROBOTS: robots, _MENU: page, script: HTTPStatus.NOT_FOUND})

    with pytest.raises(FetchError, match=message):
        fetch_script(_MENU, "soup")


_KEY = "secret&key"


def _through(*, from_home: bool = False) -> ScrapeDo:
    return ScrapeDo(_KEY, from_home=from_home)


class _ScrapeDo:
    """Stands in for Scrape.do: a body, or an error, by the address of the menu."""

    def __init__(self, pages: dict[str, bytes | Exception | HTTPStatus]) -> None:
        self.pages = pages
        self.asked: list[dict[str, str]] = []
        self.ranges = True

    def open(self, request: urllib.request.Request, *, timeout: int) -> io.BytesIO:
        assert timeout > 0
        address, _, query = request.full_url.partition("?")
        assert address == "https://api.scrape.do/"
        assert request.get_header("User-agent") == AGENT
        self.asked.append(dict(parse_qsl(query)))
        page = self.pages[self.asked[-1]["url"]]
        if isinstance(page, HTTPStatus):
            raise HTTPError(request.full_url, page, request.full_url, Message(), None)
        if isinstance(page, Exception):
            page.args = (request.full_url,)
            raise page
        wanted = request.get_header("Range")
        if wanted and self.ranges:
            first, last = map(int, wanted.removeprefix("bytes=").split("-"))
            page = page[first : last + 1]
        return io.BytesIO(page)


def test_with_a_key_everything_goes_through_scrape_do(monkeypatch: pytest.MonkeyPatch) -> None:
    web = _ScrapeDo({_ROBOTS: HTTPStatus.NOT_FOUND, _MENU: b"menu"})
    handlers: list[object] = []

    def build(*given: object) -> _ScrapeDo:
        handlers.extend(given)
        return web

    monkeypatch.setattr(urllib.request, "build_opener", build)

    assert fetch(_MENU, _through()) == b"menu"

    assert [asked["url"] for asked in web.asked] == [_ROBOTS, _MENU]
    assert {asked["token"] for asked in web.asked} == {_KEY}
    assert {asked["disableRedirection"] for asked in web.asked} == {"true"}
    assert set(handlers) == {module._NoRedirect}  # a redirect would take the key along


def test_robots_txt_is_obeyed_through_scrape_do_too(monkeypatch: pytest.MonkeyPatch) -> None:
    web = _ScrapeDo({_ROBOTS: b"User-agent: *\nDisallow: /", _MENU: b"menu"})
    monkeypatch.setattr(urllib.request, "build_opener", lambda *_handlers: web)

    with pytest.raises(FetchError, match=r"robots\.txt does not allow"):
        fetch(_MENU, _through())
    assert len(web.asked) == 1


@pytest.mark.parametrize("failing", [_ROBOTS, _MENU])
@pytest.mark.parametrize(
    ("answer", "message"),
    [
        (HTTPStatus.UNAUTHORIZED, "Scrape.do answered with status 401"),
        (HTTPStatus.TOO_MANY_REQUESTS, "Scrape.do answered with status 429"),
        (HTTPStatus.FOUND, "Scrape.do answered with status 302"),
        (HTTPStatus.BAD_GATEWAY, "Scrape.do answered with status 502"),
        (URLError("x"), "no answer from Scrape.do (URLError)"),
        (TimeoutError(), "no answer from Scrape.do (TimeoutError)"),
        (InvalidURL(), "no answer from Scrape.do (InvalidURL)"),
    ],
)
def test_no_error_shows_the_key(
    monkeypatch: pytest.MonkeyPatch, failing: str, answer: Exception | HTTPStatus, message: str
) -> None:
    web = _ScrapeDo({_ROBOTS: b"", _MENU: b"menu", failing: answer})
    monkeypatch.setattr(urllib.request, "build_opener", lambda *_handlers: web)

    with pytest.raises(FetchError) as caught:
        fetch(_MENU, _through())

    assert str(caught.value) == f"{failing}: {message}"
    printed = "".join(traceback.format_exception(caught.value))
    assert "secret" not in printed


def test_a_menu_that_is_gone_does_not_show_the_key(monkeypatch: pytest.MonkeyPatch) -> None:
    web = _ScrapeDo({_ROBOTS: b"", _MENU: HTTPStatus.NOT_FOUND})
    monkeypatch.setattr(urllib.request, "build_opener", lambda *_handlers: web)

    with pytest.raises(
        FetchError, match=r"^https://a\.rs/meni: HTTP Error 404: Not Found$"
    ) as gone:
        fetch(_MENU, _through())

    assert "secret" not in "".join(traceback.format_exception(gone.value))


def test_scrape_do_cannot_send_the_key_elsewhere() -> None:
    request = urllib.request.Request("https://api.scrape.do/?token=x")
    handler = module._NoRedirect()

    assert (
        handler.redirect_request(
            request, io.BytesIO(), HTTPStatus.FOUND, "Found", HTTPMessage(), _MENU
        )
        is None
    )


@pytest.mark.parametrize("told", ["secret&key", "secret%26key"])
def test_a_page_that_repeats_the_key_is_refused(monkeypatch: pytest.MonkeyPatch, told: str) -> None:
    web = _ScrapeDo({_ROBOTS: b"", _MENU: f"<p>{told}</p><p>650 rsd</p>".encode()})
    monkeypatch.setattr(urllib.request, "build_opener", lambda *_handlers: web)

    with pytest.raises(FetchError, match=r"^https://a\.rs/meni: Scrape\.do sent the key back$"):
        fetch(_MENU, _through())


@pytest.mark.parametrize(("from_home", "price"), [(False, 1), (True, 10)])
def test_each_address_is_opened_and_paid_once(
    monkeypatch: pytest.MonkeyPatch, *, from_home: bool, price: int
) -> None:
    other = "https://a.rs/pice"
    web = _ScrapeDo({_ROBOTS: HTTPStatus.NOT_FOUND, _MENU: b"menu", other: HTTPStatus.BAD_GATEWAY})
    monkeypatch.setattr(urllib.request, "build_opener", lambda *_handlers: web)
    through = _through(from_home=from_home)

    assert [fetch(_MENU, through), fetch(_MENU, through)] == [b"menu", b"menu"]
    with pytest.raises(FetchError):
        fetch(other, through)  # a failure costs nothing

    assert [asked["url"] for asked in web.asked] == [_ROBOTS, _MENU, other]
    assert {asked["super"] for asked in web.asked} == {str(from_home).lower()}
    assert through.credits == 2 * price


_PDF = "https://a.rs/Meni.PDF"


@pytest.mark.parametrize(("ranges", "downloads"), [(True, 3), (False, 1)])
def test_a_large_file_comes_in_parts(
    monkeypatch: pytest.MonkeyPatch, *, ranges: bool, downloads: int
) -> None:
    monkeypatch.setattr(module, "_PART", 4)
    page = b'<a href="/Meni.PDF">'
    web = _ScrapeDo({_ROBOTS: b"", _MENU: page, _PDF: b"0123456789"})
    web.ranges = ranges
    monkeypatch.setattr(urllib.request, "build_opener", lambda *_handlers: web)

    assert fetch_linked(_MENU, ["Meni"], None, _through()) == [b"0123456789"]

    assert [asked["url"] for asked in web.asked].count(_PDF) == downloads


def test_a_large_file_can_be_gone_or_endless_or_hold_the_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(module, "_PART", 7)  # so that the key is spread over two parts
    monkeypatch.setattr(module, "_MAX_BYTES", 30)
    web = _ScrapeDo({_ROBOTS: b"", _PDF: HTTPStatus.NOT_FOUND})
    monkeypatch.setattr(urllib.request, "build_opener", lambda *_handlers: web)

    for body, message in (
        (HTTPStatus.NOT_FOUND, "404"),
        (b"x" * 70, "too large"),
        (b"123" + _KEY.encode(), "sent the key back"),
    ):
        web.pages[_PDF] = body
        with pytest.raises(FetchError, match=message):
            fetch(_PDF, _through())


def test_a_menu_in_a_script_is_found_through_scrape_do(monkeypatch: pytest.MonkeyPatch) -> None:
    script = f"{_CHUNKS}/1a.js"
    page = f'<script src="{script}"></script>'.encode()
    web = _ScrapeDo({_ROBOTS: b"", _MENU: page, script: b"soup"})
    monkeypatch.setattr(urllib.request, "build_opener", lambda *_handlers: web)

    assert fetch_script(_MENU, "soup", _through()) == b"soup"
