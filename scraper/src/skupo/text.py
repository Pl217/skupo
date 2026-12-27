"""Turn a saved web page or PDF into the lines a visitor would see."""

import datetime
import json
import re
import subprocess
import zlib
from html.parser import HTMLParser
from typing import TYPE_CHECKING, override
from zoneinfo import ZoneInfo

from skupo.model import Line

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

# Codes of a WordPress menu plugin, which a site shows as they are when the plugin is off.
_CODE = re.compile(r"\[(vc_custom_heading|woodmart_menu_price)\s([^\]]*)\]")
_CODE_VALUE = re.compile(r"(\w+)=[“”″\"]([^“”″\"]*)[“”″\"]")
# A menu kept as data in a script, which builds the page from it.
_DATA = re.compile(r"^const DATA=(\[.*\]);", re.MULTILINE)
# The menu that app.emeni.rs describes for search engines, in the words of schema.org. Other sites
# have such data too, but their pages show the same dishes, and more about them.
_FOR_SEARCH = re.compile(r'<script[^>]* id="menu-structured-data">(.*?)</script>', re.DOTALL)
# What such a menu also has, but not for guests at a table: "Burrito Glovo 20%", "Tacos - FLAJER".
# The names there end after 40 characters, so a word can be cut off.
_NOT_FOR_GUESTS = re.compile(
    r"\b(?:glovo|wolt)\b|\s2[05]%$|\s- ?(?:group )?(?:kupon|flaj\w*|nagr\w*)$", re.IGNORECASE
)
_HIDDEN = frozenset({"script", "style", "noscript", "svg", "template"})
_HEADINGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})
_BLOCKS = _HEADINGS | {"p", "div", "li", "tr", "br", "section", "td", "article"}
_MAX_BYTES = 20_000_000
_PDFTOTEXT = "/usr/bin/pdftotext"
_PDFINFO = "/usr/bin/pdfinfo"
_PAGE_EDITED = re.compile(r'<meta property="article:modified_time" content="([^"]+)"')
_LISTING_EDITED = re.compile(r"Datum poslednjeg ažuriranja:(?:\s|<[^>]*>)*(\d\d)\.(\d\d)\.(\d{4})")
_PDF_SIZE = re.compile(r"^Page +(\d+) size: +([\d.]+) x ([\d.]+) pts", re.MULTILINE)
# What some PDFs have for a letter: its old Windows code, or two letters drawn as one.
_PDF_LETTERS = str.maketrans(
    {
        "\x8a": "Š",
        "\x8e": "Ž",
        "\x9a": "š",
        "\x9e": "ž",
        "\ufb00": "ff",
        "\ufb01": "fi",
        "\ufb02": "fl",
    }
)
_PDF_EDITED = re.compile(r"^ModDate:\s+(\S+)$", re.MULTILINE)


def _codes(line: Line) -> Iterator[Line]:
    """Turn menu plugin codes into the lines the plugin would have shown.

    Yields:
        The section headings, dishes, prices and descriptions; other lines as they are.
    """
    codes = _CODE.findall(line.text)
    if not codes:
        yield line
    for code, values in codes:
        value = dict(_CODE_VALUE.findall(values))
        if code == "vc_custom_heading":
            yield Line(text=value.get("text", ""), heading=True)
        else:
            for name in ("title", "price", "description"):
                yield Line(text=value.get(name, ""))


class _Page(HTMLParser):
    """Collects visible text. Scripts are skipped, never run."""

    def __init__(self) -> None:
        super().__init__()
        self.lines: list[Line] = []
        self._parts: list[str] = []
        self._hidden = 0
        self._heading = False
        self._tabs: dict[str, str] = {}
        self._tab: str | None = None
        self._tab_tag = ""

    def flush(self) -> None:
        """End the current line."""
        text = " ".join("".join(self._parts).split())
        if text:
            self.lines.append(Line(text=text, heading=self._heading))
        self._parts.clear()

    @override
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _HIDDEN:
            self._hidden += 1
        if tag in _BLOCKS:
            self.flush()
        if tag in _HEADINGS:
            self._heading = True
        values = dict(attrs)
        if "item-price" in (values.get("class") or "").split():
            self._parts.append(" ")  # or "Vinjak 5" and "330 RSD" would be one number
        self._note_tab(tag, values)

    def _note_tab(self, tag: str, attrs: dict[str, str | None]) -> None:
        """Show the title of a tab above what the tab holds, as a heading."""
        opened = attrs.get("id") or ""
        if tag == "a" or (tag == "button" and "data-tab" in attrs):
            if tag == "a":
                target = attrs.get("data-w-tab") or (attrs.get("href") or "").removeprefix("#")
            else:
                target = f"panel-{attrs['data-tab']}"
            self._tab = target or None
            self._tab_tag = tag
            self._tabs[target] = ""
        elif "tab" in (attrs.get("class") or "") or opened.startswith("panel-"):
            title = self._tabs.get(attrs.get("data-w-tab") or opened, "")
            if title:
                self.lines.append(Line(text=" ".join(title.split()), heading=True))

    @override
    def handle_endtag(self, tag: str) -> None:
        if tag == self._tab_tag:
            self._tab = None
        if tag in _HIDDEN and self._hidden:
            self._hidden -= 1
        if tag in _HEADINGS:
            self.flush()
            self._heading = False

    @override
    def handle_data(self, data: str) -> None:
        if not self._hidden:
            self._parts.append(data)
            if self._tab is not None:
                self._tabs[self._tab] += data


def _html(body: bytes) -> str:
    if body.startswith(b"\x1f\x8b"):  # archive.org keeps some pages compressed
        body = zlib.decompressobj(31).decompress(body, _MAX_BYTES)
    return body.decode("utf-8", "replace")


def _poppler(body: bytes, *command: str) -> str:
    done = subprocess.run(  # noqa: S603 - fixed programs and arguments, the PDF goes in on stdin
        command, input=body, capture_output=True, check=True, timeout=60
    )
    return done.stdout.decode("utf-8", "replace")


def _rows(row: object, field: str) -> list[dict[str, object]]:
    rows = row.get(field) if isinstance(row, dict) else None
    return [dict(each) for each in rows if isinstance(each, dict)] if isinstance(rows, list) else []


def _data_lines(groups: object) -> Iterator[Line]:
    """Show a menu kept as data the way its page does, without the descriptions.

    Yields:
        The headings, and for each dish its name and its price with the portion.
    """
    for group in _rows({"groups": groups}, "groups"):
        yield Line(text=str(group["title"]), heading=True)
        for section in _rows(group, "secs"):
            yield Line(text=str(section["sr"]), heading=True)
            for dish in _rows(section, "items"):
                yield Line(text=str(dish["sr"]))
                yield Line(text=f"{dish['price']} RSD {dish.get('vol', '')}".strip())
            for note in _rows(section, "notes"):
                yield Line(text=f"{note['label']} ({note['text']})")
                yield Line(text=f"{note['price']} RSD")


def _menu(data: object) -> object:
    return data.get("hasMenu") if isinstance(data, dict) else None


def _search_lines(page: str) -> Iterator[Line]:
    """Show the menu that a page has for search engines, without the descriptions.

    Dishes without a price, or with 0, are left out, or they would get the price of the next one.
    So are coupons, rewards and offers for delivery services.

    Yields:
        The headings, and for each dish its name and its price.
    """
    for data in _FOR_SEARCH.findall(page):
        for section in _rows(_menu(json.loads(data)), "hasMenuSection"):
            yield Line(text=str(section["name"]).strip(), heading=True)
            for dish in _rows(section, "hasMenuItem"):
                name = " ".join(str(dish["name"]).split())
                offer = dish.get("offers")
                price = offer.get("price") if isinstance(offer, dict) else None
                if isinstance(price, float | int) and price and not _NOT_FOR_GUESTS.search(name):
                    yield Line(text=name)
                    yield Line(text=f"{price:.0f} RSD")


def html_lines(body: bytes) -> list[Line]:
    """Read the visible lines of a web page.

    Returns:
        The lines in page order, with headings marked.
    """
    text = _html(body)
    if data := _DATA.search(text):
        return list(_data_lines(json.loads(data[1])))
    if lines := list(_search_lines(text)):
        return lines
    page = _Page()
    page.feed(text)
    page.close()
    page.flush()
    return [line for shown in page.lines for line in _codes(shown) if line.text]


def _parts(body: bytes, columns: Sequence[tuple[float, float]]) -> Iterator[tuple[str, ...]]:
    """Find where the columns are, given from where to where they go in percent of a page.

    Yields:
        What tells pdftotext to read only that column, page after page.
    """
    for page, width, height in _PDF_SIZE.findall(_poppler(body, _PDFINFO, "-l", "-1", "-")):
        for left, right in columns:
            start, end = (round(float(width) * edge / 100) for edge in (left, right))
            box = ("-x", start, "-y", 0, "-W", end - start, "-H", round(float(height)))
            yield tuple(map(str, ("-f", page, "-l", page, *box)))


def pdf_lines(body: bytes, columns: Sequence[tuple[float, float]] = ()) -> list[Line]:
    """Read the text of a PDF, column by column when `columns` tells where they are.

    Returns:
        The lines in page order.
    """
    text = "\n".join(
        _poppler(body, _PDFTOTEXT, *part, "-layout", "-enc", "UTF-8", "-", "-")
        for part in (_parts(body, columns) if columns else [()])
    )
    lines = text.translate(_PDF_LETTERS).replace("\f", "\n").splitlines()
    return [Line(text=line.strip()) for line in lines if line.strip()]


def menu_lines(body: bytes, columns: Sequence[tuple[float, float]] = ()) -> list[Line]:
    """Read the lines of a menu, whichever format it has.

    Returns:
        The lines in page order.
    """
    return pdf_lines(body, columns) if body.startswith(b"%PDF-") else html_lines(body)


def edited_on(body: bytes) -> str | None:
    """Find the day a menu says it was last edited.

    Returns:
        The day in Serbia, or None when the page or PDF does not tell.
    """
    if body.startswith(b"%PDF-"):
        hit = _PDF_EDITED.search(_poppler(body, _PDFINFO, "-isodates", "-"))
    else:
        page = _html(body)
        if listing := _LISTING_EDITED.search(page):
            return "-".join(reversed(listing.groups()))
        hit = _PAGE_EDITED.search(page)
    if hit is None:
        return None
    moment = datetime.datetime.fromisoformat(hit[1])
    return moment.astimezone(ZoneInfo("Europe/Belgrade")).date().isoformat()
