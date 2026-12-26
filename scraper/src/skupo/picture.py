"""Read the text of menus that are pictures, with Tesseract.

One reading is not enough: Tesseract now and then takes a line under a price for a digit. Each part
of a menu is read at several sizes, and a price is sure once most readings that have one agree.
"""

import csv
import math
import os
import re
import statistics
import subprocess
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from skupo.model import Line
from skupo.names import key, price_in, size_in, without_price, without_sizes

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

    from skupo.model import Area

_TESSERACT = "/usr/bin/tesseract"
_PDFINFO = "/usr/bin/pdfinfo"
_PDFIMAGES = "/usr/bin/pdfimages"
_PDFTOPPM = "/usr/bin/pdftoppm"
_LANGUAGES = {"cyrillic": "srp", "latin": "hrv"}
# How large to show the page, and whether to look for scattered text (11) or one block of it (6).
_READINGS = ((1.0, "11"), (0.87, "11"), (1.13, "6"), (1.27, "11"), (0.73, "6"))
_BEST_HEIGHT = 3000
_BEST_ENLARGED = 3.3  # times; a small picture turns too blurry
_LARGE_PRINT = 0.6  # of the best height; Tesseract misreads letters that are too large
_ENOUGH = 2
_ENOUGH_FOR_SIZE = 3
_AT_ONCE = os.process_cpu_count() or 1
_TIMEOUT = 110
_POINTS = 72  # in an inch
_PAGE_SIZE = re.compile(r"^Page +\d+ size: +([\d.]+) x ([\d.]+) pts", re.MULTILINE)
_PICTURE_SIZE = re.compile(  # its page, its height in pixels, and how many of them are an inch
    r"^ +(\d+) +\d+ image +\d+ +(\d+) .* (\d+) +\S+ +\S+$", re.MULTILINE
)
_HALF_PAGE = 0.5  # share of the height of the page; smaller pictures are only drawings
_SAME_ROW = 0.0045  # of the height of the page
_SAME_LARGE_ROW = 0.013
_NEXT_ROW = 0.0125
_LONGEST = 5  # times as high as wide; a longer page is one only for a phone
_PART = 1.5
_CURRENCY = re.compile(r"\b(?:RSD|ди[нм])\b", re.IGNORECASE)
_LETTERS = re.compile(r"[^\W\d_]{3}")
_DIGITS = str.maketrans("ОOoоЗзlI|", "000033111")  # noqa: RUF001 - letters that look like digits
_NEARLY_NUMBER = re.compile(
    r"(?=\S*\d|[ОOЗ]+(?:гр|gr|g)\b)([\dОOoоЗзlI|]{2,})(?=\.?$|(?:гр|тр|gr|g)\b)"  # noqa: RUF001
)
_LITRES = re.compile(r"\b[0OОoо]\s?[.,]?\s?([\dOОoоЗз]{1,3})\s?[LlЛл1I|]\b")  # noqa: RUF001 - "0.4 L"
_BLURRED_GRAMS = re.compile(r"(?<!\S)([1-9SŠ])([05Oo])[0Oo][gGEBR](?!\S)")  # "SOOB" is "500g"
_BLURRED_FOUR = re.compile(r"(?<!\S)[дАл](?=00\s?гр\b)")  # noqa: RUF001
_BLURRED_FIVE = re.compile(r"(?<!\S)(?:S5?(?=YO\b)|5?[$sS](?=\d0,00))")  # "SYO", "$20,00"
_BLURRED_YEARS = re.compile(r"(?<=\dY)0\b")
_BLURRED_KILO = re.compile(r"(?<!\S)[Il|]kg\b")
_GRAMS = re.compile(r"(?<=\d)\s?[гт][рp]\b")  # noqa: RUF001 - and read as "т"
_ODD_PRICE = re.compile(  # menus round to tens, so it may be misread, but is no less a price
    r"[^\W\d_]{3}.*(?<![\d.,])[1-9]\d?[.,]?\d[1-9]\s?(?:RSD|din|дин)?\.?$", re.IGNORECASE
)
_TOO_LONG = 30  # a row of dots, read as noughts
_WORD = re.compile(r"[^\W_]")


@dataclass(frozen=True, slots=True, kw_only=True)
class _Page:
    """A page of one of the files, with its size in points."""

    pdf: bytes
    number: int
    width: float
    height: float
    best_height: float  # in pixels, to read it
    top: float = 0  # where it starts, when it is a part of a very long page
    goes_on: bool = False  # in the next part


@dataclass(frozen=True, slots=True, kw_only=True)
class _Word:
    """A word and its place, as shares of the height of the page."""

    x: float
    y: float
    text: str
    sure: float


@dataclass(frozen=True, slots=True, kw_only=True)
class _Row:
    y: float
    text: str
    sure: float
    odd: bool = False  # whether its price can end in another digit than 0

    @property
    def price(self) -> str | None:
        hit = price_in(self.text, odd=self.odd)
        return re.sub(r"[.,]", "", hit[1]) if hit else None

    @property
    def size(self) -> str | None:
        return size_in(without_price(self.text, odd=self.odd))


def _run(command: Sequence[str], body: bytes) -> bytes:
    done = subprocess.run(  # noqa: S603 - fixed programs, the picture goes in on stdin
        command,
        input=body,
        capture_output=True,
        check=True,
        timeout=_TIMEOUT,
        env={"OMP_THREAD_LIMIT": "1"},
    )
    return done.stdout


def _as_pdf(body: bytes, language: str) -> bytes:
    """Put a picture into a PDF, which Poppler can then show at any size.

    Returns:
        The PDF; a file that is one already stays as it is.
    """
    if body.startswith(b"%PDF-"):
        return body
    return _run((_TESSERACT, "stdin", "stdout", "-l", language, "--psm", "7", "pdf"), body)


def _grams(hit: re.Match[str]) -> str:
    first = "5" if hit[1] in "SŠ" else hit[1]
    return f"{first}{hit[2].translate(_DIGITS)}0g"


def _spelled(text: str) -> str:
    """Repair digits that were read as letters, and the unit of "300 g".

    Returns:
        The text of a row, corrected.
    """
    text = _NEARLY_NUMBER.sub(lambda hit: hit[1].translate(_DIGITS), text)
    text = _BLURRED_FOUR.sub("4", _GRAMS.sub(" гр", text))  # noqa: RUF001
    text = _BLURRED_FIVE.sub("5", _BLURRED_YEARS.sub("O", text))
    text = _BLURRED_KILO.sub("1kg", _BLURRED_GRAMS.sub(_grams, text))
    return _LITRES.sub(lambda hit: f"0,{hit[1].translate(_DIGITS)}l", text)


def _same_row(area: Area) -> float:
    return _SAME_LARGE_ROW if area.large else _SAME_ROW


def _rows(words: Iterable[_Word], area: Area) -> Iterator[_Row]:
    rows: list[list[_Word]] = []
    for word in sorted(words, key=lambda word: word.y):
        if rows and word.y - rows[-1][0].y < _same_row(area):
            rows[-1].append(word)
        else:
            rows.append([word])
    for row in rows:
        row.sort(key=lambda word: word.x)
        yield _Row(
            y=statistics.mean(word.y for word in row),
            text=_spelled(" ".join(word.text for word in row)),
            sure=statistics.mean(word.sure for word in row),
            odd=area.odd_prices,
        )


def _read(page: _Page, area: Area, reading: tuple[float, str], language: str) -> list[_Row]:
    """Read one area once.

    Returns:
        Its rows from top to bottom.
    """
    share, mode = reading
    height = page.best_height * share * (_LARGE_PRINT if area.large else 1)
    width = height * page.width / page.height
    left, top, right, bottom = area.box
    place = {
        "-x": width * left,
        "-y": height * (top + 100 * page.top / page.height),
        "-W": width * (right - left),
        "-H": height * (bottom - top),
    }
    picture = _run(
        (
            *(_PDFTOPPM, "-gray", "-singlefile", "-r", f"{height * _POINTS / page.height:.3f}"),
            *("-f", str(page.number), "-l", str(page.number)),
            *(part for flag, value in place.items() for part in (flag, str(round(value / 100)))),
            "-",
        ),
        page.pdf,
    )
    table = _run((_TESSERACT, "stdin", "stdout", "-l", language, "--psm", mode, "tsv"), picture)
    found = csv.DictReader(
        table.decode("utf-8").splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE
    )
    return list(
        _rows(
            (
                _Word(
                    x=int(word["left"]) / height,
                    y=(int(word["top"]) + int(word["height"]) / 2) / height,
                    text=word["text"],
                    sure=float(word["conf"]),
                )
                for word in found
                if _WORD.search(word["text"] or "") and len(word["text"]) < _TOO_LONG
            ),
            area,
        )
    )


def _most(values: Iterable[str | None], enough: int = _ENOUGH) -> str | None:
    """Find what more than half of the readings that have a value agree on.

    Returns:
        The value, or None.
    """
    counted = Counter(value for value in values if value)
    value, votes = counted.most_common(1)[0] if counted else (None, 0)
    return value if votes >= enough and votes > counted.total() / 2 else None


def _letters(text: str) -> bool:
    return _LETTERS.search(_CURRENCY.sub("", text)) is not None


def _words_in(text: str) -> set[str]:
    return set(re.findall(r"[a-z]{3,}", key(text)))


def _shared(text: str, words: Counter[str]) -> int:
    """Count the words that other readings of the row have too, less the ones they do not have.

    Returns:
        The higher, the likelier the row is read right.
    """
    return sum(1 if words[word] >= _ENOUGH else -1 for word in _words_in(text))


def _without_noise(row: _Row, words: Counter[str]) -> str:
    """Drop the words only one reading has: a row of dots is read differently each time.

    Returns:
        The rest of the row, or all of it when no word would be left to name the dish.
    """
    rest = " ".join(
        part
        for part in row.text.split()
        if not (found := _words_in(part))
        or price_in(part, odd=row.odd)  # "3.400,00rsd"
        or any(words[word] >= _ENOUGH for word in found)
    )
    return rest if _words_in(without_price(rest, odd=row.odd)) else row.text


def _agreed(readings: Sequence[Sequence[_Row]], area: Area) -> list[tuple[float, Line]]:
    """Join the readings of one area row by row.

    Returns:
        The rows that enough readings have, as the surest one with the agreed price spells them,
        and where they are.
    """
    groups: list[list[_Row]] = []
    for row in sorted((row for rows in readings for row in rows), key=lambda row: row.y):
        if groups and row.y - groups[-1][0].y < _same_row(area):
            groups[-1].append(row)
        else:
            groups.append([row])
    rows: list[tuple[float, Line]] = []
    for group in groups:
        if len(group) < _ENOUGH:
            continue
        price = _most(row.price for row in group)
        size = _most((row.size for row in group), _ENOUGH_FOR_SIZE) if area.sizes else None
        words = Counter(word for row in group for word in _words_in(row.text))
        priced = [row for row in group if row.price]
        split = price is None and len(priced) > len(group) / 2  # fewer may be a portion
        odd = price is None and _most("odd" if _ODD_PRICE.search(r.text) else "no" for r in group)
        best = max(
            priced if split else group,
            key=lambda r: (
                *(r.price == price, _letters(r.text), _shared(r.text, words) if area.dotted else 0),
                *(r.size == size, r.sure),
            ),
        )
        text = _without_noise(best, words) if area.dotted else best.text
        text = text if size else without_sizes(text)  # small print, seldom read well
        unsure = best.price != price or odd == "odd"
        rows.append((best.y, Line(text=text, unsure=unsure, odd_price=area.odd_prices)))
    return rows


def _pages(pdfs: Iterable[bytes]) -> Iterator[_Page]:
    """Find the pages of the files. A very long one is cut into parts of 2:3, which count as pages.

    Yields:
        The pages in order.
    """
    for pdf in pdfs:
        text = _run((_PDFINFO, "-l", "-1", "-"), pdf).decode("utf-8", "replace")
        table = _run((_PDFIMAGES, "-list", "-"), pdf).decode("utf-8", "replace")
        pictures: defaultdict[int, list[tuple[int, int]]] = defaultdict(list)
        for page, pixels, per_inch in _PICTURE_SIZE.findall(table):
            pictures[int(page)].append((int(pixels), int(per_inch)))
        for number, size in enumerate(_PAGE_SIZE.findall(text), start=1):
            width, whole = map(float, size)
            height = width * _PART if whole > width * _LONGEST else whole
            large = [
                min(pixels, height * per_inch / _POINTS) if whole > height else pixels
                for pixels, per_inch in pictures[number]
                if pixels * _POINTS > _HALF_PAGE * height * per_inch
            ]
            best = min(_BEST_HEIGHT, max(large, default=0) * _BEST_ENLARGED or _BEST_HEIGHT)
            parts = math.ceil(whole / height)
            for part in range(parts):
                yield _Page(
                    pdf=pdf,
                    number=number,
                    width=width,
                    height=height,
                    best_height=best,
                    top=part * height,
                    goes_on=part + 1 < parts,
                )


def _lines(rows: Sequence[tuple[float, Line]]) -> Iterator[Line]:
    """Put a price that stands alone, half a row below its dish, next to it.

    Yields:
        The lines from top to bottom.
    """
    above: tuple[float, Line] | None = None
    for y, line in rows:
        if above is None:
            above = (y, line)
        elif (
            not _letters(line.text)
            and price_in(line.text, odd=line.odd_price)
            and y - above[0] < _NEXT_ROW
            and not price_in(above[1].text, odd=line.odd_price)
        ):
            unsure = above[1].unsure or line.unsure
            yield replace(line, text=f"{above[1].text} {line.text}", unsure=unsure)
            above = None
        else:
            yield above[1]
            above = (y, line)
    if above:
        yield above[1]


def _one_dish(rows: Sequence[Line]) -> Iterator[Line]:
    """Join the rows of an area that holds one dish.

    Yields:
        Its larger price alone, if there are two, then the whole name with the other price. Without
        a price, only the rows that may have one.
    """
    odd = any(line.odd_price for line in rows)
    priced = [(hit[1], line.unsure) for line in rows if (hit := price_in(line.text, odd=odd))]
    if not priced:
        yield from (line for line in rows if line.unsure)
        return
    *larger, (price, unsure) = priced
    for each, not_sure in larger:
        yield Line(text=each, unsure=not_sure, odd_price=odd)
    name = " ".join(" ".join(without_price(line.text, odd=odd) for line in rows).split())
    yield Line(text=f"{name} {price}", unsure=unsure, odd_price=odd)


def picture_lines(files: Iterable[bytes], script: str, areas: Sequence[Area]) -> list[Line]:
    """Read the lines of a menu made of pictures, or of PDFs with pictures.

    Returns:
        The lines area by area, each area below its title.

    Raises:
        ValueError: If an area goes past the end of its page.
    """
    language = _LANGUAGES[script]
    pool = ThreadPoolExecutor(_AT_ONCE)
    try:
        pages = list(_pages(pool.map(lambda body: _as_pdf(body, language), files)))
        for area in areas:
            if area.box[3] > 100 and not pages[area.page - 1].goes_on:
                raise ValueError(f"an area goes past the end of page {area.page}")
        jobs = [
            [
                pool.submit(_read, pages[area.page - 1], area, reading, language)
                for reading in _READINGS
            ]
            for area in areas
        ]
        lines: list[Line] = []
        for area, readings in zip(areas, jobs, strict=True):
            lines += [Line(text=area.title, heading=True)] if area.title else []
            rows = _agreed([job.result() for job in readings], area)
            lines += _one_dish([line for _, line in rows]) if area.one_dish else _lines(rows)
        return lines
    finally:
        pool.shutdown(cancel_futures=True)  # after an error, the rest would only take time
