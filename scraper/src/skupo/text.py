"""Turn a saved web page or PDF into the lines a visitor would see."""

import datetime
import json
import re
import subprocess
import zlib
from html.parser import HTMLParser
from operator import itemgetter
from typing import TYPE_CHECKING, override
from zoneinfo import ZoneInfo

from skupo.model import Line
from skupo.names import key

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

# Codes of a WordPress menu plugin, which a site shows as they are when the plugin is off.
_CODE = re.compile(r"\[(vc_custom_heading|woodmart_menu_price)\s([^\]]*)\]")
_CODE_VALUE = re.compile(r"(\w+)=[“”″\"]([^“”″\"]*)[“”″\"]")
# A menu kept as data in a script, which builds the page from it.
_DATA = re.compile(r"^const DATA=(\[.*\]);", re.MULTILINE)
# The menu that app.emeni.rs and KFC describe for search engines, in the words of schema.org. KFC
# shows only nine dishes per section on the page itself. Other sites have such data too, but their
# pages show the same dishes, and more about them.
_FOR_SEARCH = re.compile(
    r'<script[^>]*(?: id="menu-structured-data">|"application/ld\+json">'
    r"(?=[^<]*/kfc-web-ordering/))(.*?)</script>",
    re.DOTALL,
)
# Without the data, the page of KFC would seem to have lost the other dishes.
_NEEDS_DATA = '<link rel="canonical" href="https://kfc.rs/'
# What such a menu also has, but not for guests at a table: "Burrito Glovo 20%", "Tacos - FLAJER".
# The names there end after 40 characters, so a word can be cut off.
_NOT_FOR_GUESTS = re.compile(
    r"\b(?:glovo|wolt)\b|\s2[05]%$|\s- ?(?:group )?(?:kupon|flaj\w*|nagr\w*)$", re.IGNORECASE
)
# What a page made with Next.js brings along to build itself from, in pieces.
_PIECE = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)')
# The price for pickup in the web shop of Caribic. Its page also has one for delivery.
_AT_PICKUP = "price_pokupisam"
_DIAMETER = re.compile(r"(\d+)\s?cm")
# A section or a dish in a script: `{id:"soup",name:T("Čorba","Soup"),price:350`.
_TEXT = r'"(?:[^"\\]|\\.)*"'
_ENTRY = re.compile(rf'\{{id:"[^"]*",name:[\w$]+\(({_TEXT})(?:,{_TEXT})*\),(emoji:)?')
_ENTRY_PRICE = re.compile(r"\bprice:(\d+)")
_ENTRY_SIZE = re.compile(r'\bsize:"([^"]*)"')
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
                price = float(offer.get("price") or 0) if isinstance(offer, dict) else 0
                if price and not _NOT_FOR_GUESTS.search(name):
                    yield Line(text=name)
                    yield Line(text=f"{price:.0f} RSD")


def _products(data: object) -> list[dict[str, object]]:
    """Find the products of a web shop, wherever its page keeps them.

    Returns:
        The first list of products; empty when there is none.
    """
    if isinstance(data, dict) and (rows := _rows(data, "products")):
        return rows
    parts = data.values() if isinstance(data, dict) else data if isinstance(data, list) else []
    return next((rows for part in parts if (rows := _products(part))), [])


def _sizes(product: dict[str, object]) -> Iterator[tuple[str, int]]:
    """Find the sizes a product comes in, each with what it adds to the price.

    Yields:
        What to write after the name. Two kinds of dough with one diameter are the same size.
    """
    for choice in _rows(product["additions_categories"], "data"):
        if key(str(choice["label"])) in {"odabir velicine", "velicine"}:
            for size in _rows(choice["additions"], "data"):
                label = str(size["label"])
                width = _DIAMETER.search(label)
                more = size[_AT_PICKUP]
                yield (
                    f" {width[1]} cm" if width else f", {label.lower()}",
                    more if isinstance(more, int) else 0,
                )


def _shop_lines(page: str) -> Iterator[Line]:
    """Show the web shop of Caribic with its prices for pickup, without the descriptions.

    Yields:
        The headings, and for each dish and size its name and its price.
    """
    if _AT_PICKUP not in page:
        return
    pieces = "".join(json.loads(piece) for piece in _PIECE.findall(page))
    rows = [row for row in pieces.split("\n") if f'"{_AT_PICKUP}"' in row]
    title = ""
    for product in _products([json.loads(row.split(":", 1)[1]) for row in rows]):
        category = product["category"]
        name = str(category["name"]) if isinstance(category, dict) else ""
        if name != title:
            title = name
            yield Line(text=title, heading=True)
        price = product[_AT_PICKUP]
        if isinstance(price, int):
            sizes = dict(_sizes(product)) or {"": 0}
            for size, more in sorted(sizes.items(), key=itemgetter(1)):
                yield Line(text=f"{product['name']}{size}")
                yield Line(text=f"{price + more} RSD")


def script_lines(body: bytes, start: str, end: str) -> list[Line]:
    """Read a menu that a page keeps in a script, from the text `start` up to the text `end`.

    A dish without a price is left out, or it would get the price of the next one.

    Returns:
        The headings, and for each dish its name and its price with the portion.

    Raises:
        ValueError: If the script does not have both texts, or has an entry written in another way.
    """
    _, found, rest = body.decode("utf-8", "replace").partition(start)
    menu, ended, _ = rest.partition(end)
    if not found or not ended:
        raise ValueError(f"the script has no part from {start!r} to {end!r}")
    lines: list[Line] = []
    entries = [*_ENTRY.finditer(found + menu)]
    if len(entries) != (there := (found + menu).count('{id:"')):
        raise ValueError(f"only {len(entries)} of the {there} entries in the script can be read")
    ends = [*(entry.start() for entry in entries[1:]), None]
    for entry, stop in zip(entries, ends, strict=True):
        name = Line(text=json.loads(entry[1]), heading=entry[2] is not None)
        about = (found + menu)[entry.end() : stop]
        if name.heading:
            lines.append(name)
        elif price := _ENTRY_PRICE.search(about):
            size = _ENTRY_SIZE.search(about)
            lines += [name, Line(text=f"{price[1]} RSD {size[1] if size else ''}".strip())]
    return lines


def html_lines(body: bytes) -> list[Line]:
    """Read the visible lines of a web page.

    Returns:
        The lines in page order, with headings marked.

    Raises:
        ValueError: If KFC's page no longer has its menu as data.
    """
    text = _html(body)
    if data := _DATA.search(text):
        return list(_data_lines(json.loads(data[1])))
    if lines := [*_search_lines(text), *_shop_lines(text)]:
        return lines
    if _NEEDS_DATA in text:
        raise ValueError("the page of KFC has no menu in its data")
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
