"""Rules that find dishes and prices in a menu's lines, one per kind of layout."""

import re
from dataclasses import replace
from itertools import pairwise, zip_longest
from typing import TYPE_CHECKING

from skupo.model import Dish, Kind, Line, Mistake
from skupo.names import clean, key, price_in, section_name, size_in, without_price

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Sequence

    from skupo.model import Layout

type Reader = Callable[[Sequence[Line]], Iterator[Dish]]

_NUMBER = r"(\d{1,2}\.\d{3}|\d{2,5})"
_PRICE_LINE = re.compile(
    rf"{_NUMBER}(?:,00|(?:,00)?\s*(?:rsd|рсд|din\.?)(\s[\d.,]*\s?\w{{1,8}}\.?)?)", re.IGNORECASE
)
_NUMBERED = re.compile(r"\d+\.\s+\D")
_ONE_LINE = re.compile(
    rf"(\S.*?)[\s,]*{_NUMBER}\s*(?:rsd|din|дин)\b\.?\s*"
    r"(\(.*\)|\|.*|/kg|/ ?(?:kom\. )?[\d.]+(?:k?g|ml))?",
    re.IGNORECASE,
)
_CATEGORY_PRICE = re.compile(
    rf"\D(?:(?!рсд).)*? {_NUMBER},00 рсд(?: .*)?|{_NUMBER} din\. Dodaj u korpu"
)
_TWO_PORTIONS = re.compile(
    rf"(\S.*?)[\s.]*(\d+\s?g)\s?/\s?(\d+\s?g)\s+{_NUMBER}\s?/\s?{_NUMBER} din", re.IGNORECASE
)
_LAST_NUMBER = re.compile(rf"(\S.*?)[\s.]+{_NUMBER}\s*(?:rsd)?")
_AMOUNT_PRICE = re.compile(
    rf"(?:(\d\S*|kom)\s+)?{_NUMBER}(?:[.,]00|\s*(?:din|rsd)\.?)(?:\s\D*)?", re.IGNORECASE
)
_SIZE_ONLY = re.compile(r"\d[\d.,]*\s?\w{1,2}\.?")
_LETTER_PRICE = re.compile(r"(XL|L|M)?(?:\d+×\d+ cm| - \d jaja)?(\d{2,5})din")  # noqa: RUF001 - as on the site
_BOTTLE_PRICE = re.compile(r"(.+) (0\.\d+)(\d{3})din")
_PER_KILO = re.compile(r"(?<=[^\W\d_])кг$")  # glued to the name: "Лигње на жарукг"
_AGE = re.compile(r"\s(?:- )?(\d{1,2})\s?[gг]\.?$")  # noqa: RUF001 - years, in Cyrillic too
_LITRES = re.compile(r"\d[\d.,]*\s?[lл]\b")
_NOTE = re.compile(r"(?!.*\b(?:alk|алк)\b)(?:\S+ ){7,}\S+\.")  # a sentence, not a dish
_COMMAS_PRICES = re.compile(r"(.+?),{2,}\s*(\d+(?:/ ?\d+)*)(?:rsd)?")
_LETTER_LIST = re.compile(r"M-(\d+), L-(\d+), XL-(\d+)")
_SENTENCE = re.compile(r"\b(?:je|је)\b")  # noqa: RUF001 - Latin and Cyrillic
_SIZE_FIRST = re.compile(r"\(?\d[\d.,]*\s?\w{1,2}\b")
_SIZE_LAST = re.compile(r"[-\u2013]\s*(\d[\d.,]*\s?\w{1,2})$")
_SLASH_PRICES = re.compile(r"\d{2,4}(?:\s*/\s*\d{2,4})*")
_ROW = re.compile(
    rf"(\S.*?)(?:\s{{2,}}(?:porcija|komad|kugla|šolja))?\s+{_NUMBER}[.,]00(?: RSD)?", re.IGNORECASE
)
_DASH = re.compile(rf"(.+?) - {_NUMBER} ?дин[.,]?(?: / {_NUMBER}(?: ?дин\.?)?)?")
_BARE_PRICE = re.compile(rf"{_NUMBER}(?:,00)?")
_WEIGHT_AT_EDGE = re.compile(r"^\(?\d[\d.,]*\s?k?g\b|\d[\d.,]*\s?k?g$")
_BARE_PRICES = re.compile(rf"{_NUMBER}(?:\s*/\s*{_NUMBER})?")
_WITH_CODE = re.compile(rf"[A-Z]?\d*\.?\s+(\S.*?)\s*{_NUMBER}\s?RSD(.*)")
_NAME_WEIGHT = re.compile(r"(?:(\S.*?)\s{3,})?((?:\d+ / )?\d+\s?g)")
_PRICE_RIGHT = re.compile(rf"(.*?)\s*(/ )?{_NUMBER} rsd")
_GLUED_PRICE = re.compile(rf"(.*?){_NUMBER} RSD")
_PRICE_ABOVE = re.compile(rf".*?{_NUMBER} (?:RSD|rsd (/ kg))")
_COLUMNS = re.compile(rf"(\S.*?)(?:\s+(\d\S*\s?(?:l|k?g|kom\.)|kom\.|porcija))?\s+{_NUMBER}\s?rsd")
_VARIANT_PRICE = re.compile(rf"{_NUMBER}(?:\.00| DIN)?")
_MEASURE = re.compile(r"[\d,]+(?: GR)?")
_PORTION_PRICES = re.compile(r"[\d.]{2,6}(?:/[\d.]{3,6})?(?: - [\d.]{3,6}/[\d.]{3,6})?")
_ROW_WITH_DASH = re.compile(rf"(?:\|\| )?(\S.*?) \u2013 {_NUMBER},00")
_NAME_END = re.compile(r"\s+(?:[\d.]+\s?)?(?:k?gr?|kom|porcija)\b|\s*\(")
_SIZES = re.compile(r"\s(\d+(?:/\d+)*)\s?g$")
_PRICES = re.compile(r"\d+(?: / \d+)*(?= rsd$)")
_THREE_SIZES = re.compile(
    r"(\w+) \d\d · (\w+) \d\d · (\w+) \d\d(\d{3,4}) \u2013 (\d{3,4}) \u2013 (\d{3,4})"
)
_LAST_PRICE = re.compile(rf"(?:(0\.\d+l)\s?/\s?)?{_NUMBER}(?:rsd|,00 RSD)?")
_PORTION_LINE = re.compile(r"(?:.*\. ?)?(\d+ grama)")
_RANGE = re.compile(r"(\d[\d ]*) RSD \u2013 (\d[\d ]*) RSD.*|(\d[\d ]*) RSD")
_TWO_PRICES = re.compile(r"(\d[\d.,]*) din(?: (\d[\d.,]*) din)?")
_DIN_LINE = re.compile(r"(\d{2,4})din")
_PRICES_ABOVE = re.compile(r"\d{2,4}(?: \d{2,4})*")
_GLUED_DRINK = re.compile(r"(\D.*?)\s?(0,0[35]|0,25|0,[2357]|1/1)?(\d{2,3})")
_ALL_SIZES = re.compile(r"\d+ (?:k?g|gr)\b")
_FILLING = re.compile(r"(?!dodatak)(\S.*?) - (\d{3,4}) din")
_DINARS = re.compile(r"\s?ди", re.IGNORECASE)
_REAL = re.compile(r"[^\W\d_]{3}|7 ?[Uu]p|^UP$")
_REAL_END = re.compile(  # an age can stand last: "Chivas Regal 12", "Aberlour 12YO"
    r"[^\W\d_]{3}|7 ?[Uu]p$|^UP$|^\d{2}$|^(?:\d{1,2}YO|XO|VS)$"
)
_NO_SIZE = re.compile(r"[2-9]\d{3} ml|\d g")  # a lost comma ("0,7l") or digit
_DINAR_PRICE = re.compile(r"(?<![\d.,])([1-9] \d{3}|[1-9]\d?\.?\d{3}|[1-9]\d{1,2})\s*дин\b\.?")
_FILLER = re.compile(r"_+|\.{2,}")
_PORTION = re.compile(
    r"\s*\((?:порција|1? ?шољица|комад|(?:\d+ )?(?:ком|kom)\.?|[\d,]+ (?:g|kg|l))\)"
)
_PORTION_START = re.compile(
    r"\s*(?:(?<!\S)[\d,]+\s?(?:кг|гр|л)|порција|(?:\d )?комада?|(?<!\S)ком)\s*$"  # noqa: RUF001
)
_PORTION_WORD = re.compile(
    r"(?<!\d)[ .,]+(?:порција|комад|ком|kom|por|piece|шољица|šolja)\b\W*$", re.IGNORECASE
)
_LABEL = re.compile(r"\s*(\([^()]*\))$")
_THIMBLE = re.compile(r"\(0,0(\d) l\)")
_SIDE_BY_SIDE = re.compile(  # with one space, only after a size: "0,2 390"
    r"(\S+(?: \S+)*)(?: {2,}|(?<= 0,\d) )([1-9]\d{1,3}(?:/[1-9]\d{1,3})*)(?= {2,}|$)"
)
_DOTS = re.compile(r"(?:\s*\.){2,}\s*|\s\.\s")  # between the columns, but not in "13. Juli"
_DOTS_PRICE = re.compile(rf"{_NUMBER}(?:[.,]00| ?din\.)")
_TWO_SIZES = re.compile(r"0[.,]\d+/0[.,]\d+")
_PRICE_LEFT = re.compile(rf"{_NUMBER} (?:RSD|RDS)(?:\s{{3,}}(\S.*))?")  # "RDS" is a slip
_PRICE_FAR_RIGHT = re.compile(rf"(\S.*?)\s{{3,}}{_NUMBER} RSD")
_CAPITALS = re.compile(r"[^\W\d_a-zčćšžđ]{4}")
_NUMBERED_NAME = re.compile(r"\d+\.\s+(\S.*?)(?:\.{2,}|\s{3,}|$)")
_ACROSS = re.compile(r"^[^\W\d_]+ (\d\d)cm\b")
_DIN_PRICES = re.compile(r"\b(\d{3,4})(?=\s+din\b|$)")
_WHOLE = 1.8  # times the price of a piece, at least
_CENTS = r"(?<![\d.])([1-9]\d{0,2}\.\d{3}|[1-9]\d{1,3}),\s*00"
_CENTS_PRICES = re.compile(rf"{_CENTS}(?:\s*/\s*{_CENTS})?")
_SMALL_AND_LARGE = re.compile(r"\s+M ?/ ?V$")
_ALLERGENS = re.compile(r"\s[A-Z](?:, ?[A-Z])*$")
_ONE_PORTION = re.compile(r"\d+g|0,\d+")
_ONE_OR_MORE = re.compile(r"\b(\d) ili (\d)\b")
_LABELLED_PRICE = re.compile(
    r"(?:Price|Cena:\s*)(\d{1,2}[.,]\d{3}|\d+)(?:[.,]\d\d)?\s*RSD(?:\s+(\d+\s*g))?"
)
_DIAMETER_PRICE = re.compile(rf"{_NUMBER} din")
_GLUED_AT_END = re.compile(r"(.*?\D)(\d{1,2}\.\d{3}|\d{2,4}),00")
_STRENGTH = re.compile(r"\s*\(VOL\.[^)]*\)")
_PRICE_AT_RIGHT = re.compile(rf"(?:(\S.*?)\s{{3,}})?{_NUMBER} din\.")
_SPACED_PRICE = re.compile(
    r"([^\s/].*?)\s{2,}(?:0 )?([1-9](?:[ .]{0,3}\d){1,4}) ?, ?0 ?0(?:\s{2,}.*)?"
)
_PORTIONS_IN_ROW = re.compile(rf"(\S.*?)\s{{2,}}({_NUMBER}(?:/{_NUMBER})?) din")
_TWO_WEIGHTS = re.compile(r"\s+(\d+)g?/(\d+)g$", re.IGNORECASE)
_PRICES_THEN_CATEGORY = re.compile(rf"({_NUMBER}(?:/{_NUMBER})?) ?din")
_SIZE_COLUMNS = re.compile(r"\S.*? (Cena(?=\s|$)|(?:(?:M|L|XL|XXL)(?:\s|$)){2,}).*")
_COLUMN_PRICE = re.compile(r"\u2014|(\d+(?: / \d+)*)\*? RSD")
_RSD_PRICES = re.compile(r"(\d+) RSD(?: / (\d+) RSD)?", re.IGNORECASE)
_WEIGHTS_LINE = re.compile(r"(\d+ ?g)(?: / (\d+ ?g))?", re.IGNORECASE)
_GLUED_RSD = re.compile(r"(\S.*?)([1-9]\d?\.\d{3}|[1-9]\d{1,2}) RSD\b.*")
_PATTIES = re.compile(r"(\D+)\d×\d+ g")  # noqa: RUF001 - the sign as on the site
_BADGE = re.compile(r"\s+(?:Bestseller|Signature|Novo)$")
_PRICE_AND_SALE = re.compile(r"(\S.*?) \+?((?:\d{2,4} rsd / )*\d{2,4})(?: rsd.*)?", re.IGNORECASE)
_SIZE_AND_PRICE = re.compile(r"(?:(\d\.\d+l) / )?(\d{2,4}) rsd", re.IGNORECASE)
_SIZES_AT_END = re.compile(
    r"\s(\d[\d.]*(?:gr|l)?(?: / \d[\d.]*(?:gr|l)?)+|0\.\d+|\d+gr)$"  # not the 5 of "Vinjak 5"
)
_THREE_CHOICES = re.compile(r"(\S.*) (\w+)/(\w+)/(\w+) (\d+)/(\d+)/(\d+) din")
_CHOICE = re.compile(r"(.+) \((\S+?) ?/ ?(\S+)( kom)?\)")
_DINAR_LINE = re.compile(r"(.*?)(\d{1,2},\d{3}|\d{2,3})\.00дин")
_AMOUNT_LINE = re.compile(r"\d+ ?(?:g|ml)\.?")
_LONGEST_NAME = 100  # anything longer is a paragraph about the food
LOWEST_PRICE = 50  # dinars; menus with less are nearly always missing a digit
_PIZZA_SIZES = ("mala", "srednja", "velika")
_LETTERS = ("M", "L", "XL")
_BEER_SIZES = ("300 ml", "500 ml")


def _number(text: str) -> int:
    return int(text.replace(".", "").replace(" ", ""))


def _between_slashes(text: str | None) -> list[str]:
    return text.split("/") if text else []


def price_below(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a dish, its description, and a line with only the price.

    A price per kilogram gets a name of its own, because the menu can also have a portion. The
    "12 g." of a whisky are years when its glass is on another line.

    Yields:
        The dishes in menu order.
    """
    block: list[str] = []
    for line in lines:
        if line.heading or _NUMBERED.match(line.text):
            block = [] if line.heading else [line.text]
        elif (hit := _PRICE_LINE.fullmatch(line.text)) is None:
            if not _NOTE.fullmatch(line.text):
                block.append(line.text)
        else:
            names = [text for text in block if len(text) <= _LONGEST_NAME]
            if names:
                if any(_LITRES.match(text) for text in block):
                    block = [_AGE.sub(r" \1 godina", text) for text in block]
                    names[0] = _AGE.sub(r" \1 godina", names[0])
                size = size_in(" ".join([hit[2] or "", *block]))
                name = _PER_KILO.sub(" (кг)", names[0])
                yield Dish(name=clean(name), price=_number(hit[1]), size=size)
            block = []


def slash_sizes(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a dish followed by one price, or by "small / medium / large".

    Yields:
        One dish per price, named after its size.
    """
    before = ""
    size: str | None = None
    for line in lines:
        if _SLASH_PRICES.fullmatch(line.text) and before:
            prices = [int(price) for price in line.text.split("/")]
            labels = _PIZZA_SIZES if len(prices) > 1 else ("",)
            for label, price in zip(labels, prices, strict=False):
                yield Dish(name=f"{before} {label}".strip(), price=price, size=size)
        before = clean(line.text)
        size = size_in(line.text)


def price_at_end(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read rows that hold the dish, dots, maybe an amount, and the price.

    A long dish has its price on the next row, after the translation: "/ Fried cheese/ 620,00".

    Yields:
        The dishes in menu order.
    """
    before = ""
    for line in lines:
        if hit := _ROW.fullmatch(line.text):
            name = before if hit[1].startswith("/") else hit[1]
            yield Dish(name=clean(name), price=_number(hit[2]), size=size_in(hit[1]))
        before = line.text


def after_dash(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read "DISH 310 g - 420 din."; draught beer has a 0.3 l and a 0.5 l price.

    "ПРОМО" lines are an afternoon offer, not the normal price, so they are left out.

    Yields:
        The dishes in menu order.
    """
    for line, following in zip_longest(lines, lines[1:]):
        hit = None if line.text.startswith("ПРОМО") else _DASH.fullmatch(line.text)
        if hit is None:
            continue
        name = hit[1]
        if hit[3] is None:
            if " / " in name:  # 20 litres with a tap: "BEER / STYLE / STRENGTH - 16.000 din."
                name = "Točilica 20 l " + " ".join(name.split(" / ")[:2])
            yield Dish(name=clean(name), price=_number(hit[2]), size=size_in(name))
            continue
        beer = " ".join([name, *(following.text.split(" / ")[:2] if following else ())])
        for size, price in zip(_BEER_SIZES, (hit[2], hit[3]), strict=True):
            yield Dish(name=beer, price=_number(price), size=size)


def one_line(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read "DISH, 650 din", with the amount in the name, after the price or on the next line.

    A line can have two portions: "Daska ... 500g /250g  2200/1100 din", or three choices:
    "Preliv mali/srednji/veliki 50/60/70 din".
    An older layout has a dish, "650 RSD", and the dish once more as a heading.

    Yields:
        The dishes in menu order.
    """
    before = ""
    for line, following in zip_longest(lines, lines[1:]):
        name, before = before, line.text
        price = _PRICE_LINE.fullmatch(line.text)
        if price and following and following.heading and following.text == name:
            yield Dish(name=clean(name), price=_number(price[1]))
            continue
        if both := _TWO_PORTIONS.fullmatch(line.text):
            for size, cost in ((both[2], both[4]), (both[3], both[5])):
                yield Dish(name=clean(both[1]), price=_number(cost), size=size_in(size))
            continue
        if three := _THREE_CHOICES.fullmatch(line.text):
            for at in (2, 3, 4):
                yield Dish(name=f"{clean(three[1])} {three[at]}", price=int(three[at + 3]))
            continue
        hit = _ONE_LINE.fullmatch(line.text)
        if hit is None or len(clean(hit[1])) > _LONGEST_NAME or _SENTENCE.search(line.text):
            continue
        below = following.text if following else ""
        amount = _SIZE_FIRST.match(below) or _SIZE_LAST.search(below)
        note = "1 kg" if hit[3] == "/kg" else hit[3] or ""
        size = size_in(hit[1]) or size_in(note) or size_in(amount[0] if amount else "")
        yield Dish(name=clean(hit[1]), price=_number(hit[2]), size=size)


def last_number(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read "Dish 350gr 1800rsd" and "Dish 400gr 1450", where the currency is often missing.

    Yields:
        The dishes in menu order.
    """
    for line in lines:
        hit = None if line.heading else _LAST_NUMBER.fullmatch(line.text)
        if hit is not None and len(line.text) <= _LONGEST_NAME:
            yield Dish(name=clean(hit[1]), price=_number(hit[2]), size=size_in(hit[1]))


def under_heading(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a dish in a heading with "0,3l 340,00" or "240 din." below, one line per portion.

    The portion can also stand alone above the heading. Dishes that are only numbered, such as
    "3. Pancake", are named after what is in them.

    Yields:
        One dish per price.
    """
    name = before = ""
    size: str | None = None
    about: list[str] = []
    for line in lines:
        if line.heading:
            name = line.text
            size = size_in(before) if _SIZE_ONLY.fullmatch(before) else None
            about = []
        elif name and (hit := _AMOUNT_PRICE.fullmatch(line.text)):
            full = ": ".join(
                [name, *([", ".join(about).replace(", (", " (")] if _NUMBERED.match(name) else [])]
            )
            # "03,l" and "033l" are slips for "0,3l" and "0,33l".
            amount = re.sub(r"^0[.,]?(\d+)[.,]?(?=l)", r"0,\1", hit[1] or "")
            yield Dish(
                name=clean(full),
                price=_number(hit[2]),
                size=size_in(amount) or size or size_in(name),
            )
        else:
            about.append(line.text)
        before = line.text


def letter_sizes(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read pizzas in M, L and XL: sizes, prices and the cart button without spaces.

    The site's older layouts have the prices in the heading, "Amigos,,,,,490/ 1050/ 1390", or in
    one above it, "M-420, L-850, XL-1150".

    Yields:
        One dish per price, named after its size.
    """
    name = before = ""
    above: Sequence[str] = ()
    for line in lines:
        if hit := _LETTER_LIST.fullmatch(line.text):
            above = [str(price) for price in hit.groups()]
        elif hit := _COMMAS_PRICES.fullmatch(line.text):
            prices = hit[2].split("/")
            labels = _LETTERS if len(prices) > 1 else ("",)
            for label, price in zip(labels, prices, strict=False):
                yield Dish(name=f"{clean(hit[1])} {label}".strip(), price=int(price))
        elif line.heading:
            name = clean(line.text)
            for label, price in zip(_LETTERS, above, strict=False):
                yield Dish(name=f"{name} {label}", price=int(price))
            above = ()
        elif line.text.endswith("dinDodaj"):  # the "add to cart" button
            text = line.text.removesuffix("Dodaj")
            # The price of a drink with a picture is on the next line, after an "i" (info).
            bottle = _BOTTLE_PRICE.fullmatch(text) or _BOTTLE_PRICE.fullmatch(
                before + text.removeprefix("i")
            )
            if bottle:
                yield Dish(name=bottle[1], price=int(bottle[3]), size=size_in(bottle[2]))
                continue
            weight = re.search(r"\d+\s?(?:gr?|ml)\.?$", before)
            for label, price in _LETTER_PRICE.findall(text):
                size = size_in(weight[0]) if weight and not label else None
                yield Dish(name=f"{name} {label}".strip(), price=int(price), size=size)
        before = line.text


def price_between(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a dish, a line with only the price, and a line that starts or ends with the weight.

    Yields:
        The dishes in menu order.
    """
    for name, price, below in zip_longest(lines, lines[1:], lines[2:]):
        hit = _BARE_PRICE.fullmatch(price.text) if price else None
        if hit is None:
            continue
        weight = _WEIGHT_AT_EDGE.search(below.text) if below and not below.heading else None
        size = size_in(weight[0]) if weight else size_in(name.text)
        yield Dish(name=clean(name.text), price=_number(hit[1]), size=size)


def name_then_price(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a dish, maybe a description, and a line with only the price.

    A drink can have two prices, "260 / 5.800", for the "0.03 / 0.7" on the line above.

    Yields:
        One dish per price.
    """
    block: list[str] = []
    for line in lines:
        hit = None if line.heading else _BARE_PRICES.fullmatch(line.text)
        if hit and block:
            prices = [price for price in hit.groups() if price]
            sizes = block[-1].split("·")[-1].split("/") if len(prices) > 1 else [block[0]]
            for price, size in zip(prices, sizes, strict=False):
                yield Dish(name=clean(block[0]), price=_number(price), size=size_in(size))
        if hit or line.heading:
            block = []
        else:
            block.append(line.text)


def with_code(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read "703 Fried fish 880 RSD", where a long name goes on below the price.

    Yields:
        The dishes in menu order.
    """
    dishes: list[tuple[list[str], int]] = []
    for line in lines:
        if hit := _WITH_CODE.fullmatch(line.text):
            dishes.append(([hit[1], hit[3]], _number(hit[2])))
        elif dishes:
            dishes[-1][0].append(line.text)
    for words, price in dishes:
        name = " ".join(words)
        yield Dish(name=clean(name), price=price, size=size_in(name))


def weight_then_price(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a PDF with "Dish     250g" and the price at the end of one of the next lines.

    Two dishes can share a line: "Platter/ Small platter     560 / 300g", then "3100 rsd" and
    "/ 2150 rsd".

    Yields:
        The dishes in menu order.
    """
    names: list[str] = []
    weights: list[str] = []
    before = ""
    for line in lines:
        if hit := _NAME_WEIGHT.fullmatch(line.text):
            names = _between_slashes(hit[1])
            weights = _between_slashes(hit[2])
        elif hit := _PRICE_RIGHT.fullmatch(line.text):
            if not hit[2] and not names:  # the dish is on the price's line, or above a list
                names = [hit[1] if hit[1][:1].isupper() else before]
            if names:
                size = size_in(f"{weights.pop(0).strip(' g')} g") if weights else size_in(hit[1])
                yield Dish(name=clean(names.pop(0)), price=_number(hit[3]), size=size)
        elif line.text[0].isupper():
            before = line.text


def price_above(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read "1.680 RSD" with the dish in a heading below, maybe followed by "za 2" (for two).

    The price can be for a kilo: "2000 rsd / kg".

    Yields:
        The dishes in menu order.
    """
    price: re.Match[str] | None = None
    for line, following in zip_longest(lines, lines[1:]):
        if line.heading and price:
            name = line.text
            if following and re.fullmatch(r"za \d+", following.text):
                name = f"{name} ({following.text})"
            size = size_in("1 kg") if price[2] else None
            yield Dish(name=clean(name), price=_number(price[1]), size=size)
            price = None
        elif not line.heading and (hit := _PRICE_ABOVE.fullmatch(line.text)):
            price = hit


def price_glued(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a dish and "description · 500 g1.600 RSD" below, or both on one line: "Cezar920 RSD".

    Brandies come after a line with their maker, "Zarić — Kosjerić, Srbija", which is added to
    their names.

    Yields:
        The dishes in menu order.
    """
    block: list[str] = []
    maker = ""
    for line in lines:
        if line.heading:
            block = []
            maker = ""
        elif hit := _GLUED_PRICE.fullmatch(line.text):
            if len(block) > 1:
                maker = block[-2].partition(" — ")[0] if " — " in block[-2] else ""
            name = f"{block[-1] if block else hit[1]} {maker}"
            yield Dish(name=clean(name), price=_number(hit[2]), size=size_in(hit[1]))
            block = []
        else:
            block.append(line.text)


def columns(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a PDF table: "DISH   400 g   590rsd", below the title of the section.

    A long name takes two rows. The price is on the second one for food, on the first for drinks.

    Yields:
        The dishes in menu order.
    """
    dishes: list[Dish] = []
    start = ""
    for at, line in enumerate(lines):
        if hit := _COLUMNS.fullmatch(line.text):
            name = clean(f"{start} {hit[1]}")
            dishes.append(Dish(name=name, price=_number(hit[3]), size=size_in(hit[2] or "")))
            start = ""
        elif dishes and (dishes[-1].size or "").endswith("ml"):
            dishes[-1] = replace(dishes[-1], name=f"{dishes[-1].name} {line.text}")
        elif at:
            start = line.text
    yield from dishes


def dinars_in_row(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a PDF with "Кајмак___490 дин." or "Лоза (0,03 l) 170 дин. (0,05 l) 200 дин.".

    A label moves with the portion: "Српска (мала) (150 g) 400 дин. (велика) (300 g) 600 дин.".
    Beer for 0,03 l is a slip for 0,3 l. A price for a service, such as music, is not a dish.

    Yields:
        One dish per price.
    """
    beer = False
    for line in lines:
        if "www." in line.text:
            continue
        first = ""
        end = 0
        for hit in _DINAR_PRICE.finditer(line.text):
            part = _FILLER.sub(" ", line.text[end : hit.start()]).strip(" .")
            end = hit.end()
            if "(услуга)" in part:
                continue
            if beer:
                part = _THIMBLE.sub(r"(0,\1 l)", part)
            name = _PORTION_START.sub("", _PORTION.sub("", part)).strip(" .")
            if first and (not name or _LABEL.fullmatch(name)):
                name = f"{_LABEL.sub('', first)} {name}" if name else first
            else:
                first = name
            yield Dish(name=clean(name), price=_number(hit[1]), size=size_in(part))
        beer = key(line.text) == "piva" if not end else beer


def dots_between(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a PDF with "Kajmak . . . 150gr . . . 1.600.00", maybe with a description in between.

    "1/1" is a litre. With "0.50/0.33" and one price, the size is unknown.

    Yields:
        The dishes in menu order.
    """
    for line in lines:
        name, *others = _DOTS.split(line.text)
        if others and (hit := _DOTS_PRICE.fullmatch(others[-1])):
            amount = others[-2] if len(others) > 1 else ""
            size = None if _TWO_SIZES.search(amount) else size_in(amount)
            yield Dish(
                name=clean(name),
                price=_number(hit[1]),
                size="1000 ml" if amount == "1/1" else size,
            )


def side_by_side(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a PDF with "Čaj   210", without a currency, where a row can have two dishes.

    One dish can have several portions, "Krilca - 500g/1kg   730/1350", or kinds:
    "Omlet šunka/pančeta   340/360".

    Yields:
        One dish per price.
    """
    for line in lines:
        for hit in _SIDE_BY_SIDE.finditer(line.text):
            name, prices = hit[1].replace("/ ", "/"), hit[2].split("/")
            if len(prices) == 1:
                yield Dish(name=clean(name), price=_number(prices[0]), size=size_in(name))
                continue
            start, _, last = name.rpartition(" ")
            options = last.split("/")
            sizes = [size_in(option) for option in options]
            if len(options) != len(prices) or (any(sizes) and not all(sizes)):
                continue  # whose price is which is not clear, or "150/300g"
            for option, size, price in zip(options, sizes, prices, strict=True):
                full = start if size else f"{start} {option}"
                yield Dish(name=clean(full), price=_number(price), size=size)


def name_and_translation(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a PDF with a dish, its translation and "400 din.", which can be right of the latter.

    Yields:
        The dishes in menu order.
    """
    block: list[str] = []
    for line in lines:
        hit = _PRICE_AT_RIGHT.fullmatch(line.text)
        block += [] if hit and hit[1] is None else [hit[1] if hit else line.text]
        if hit and block:
            name = block[-2:][0]
            yield Dish(name=clean(name), price=_number(hit[2]), size=size_in(name))
            block = []


def spaced_digits(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a PDF with "Lazanje   1 . 1 5 0 , 00", where the digits stand apart.

    A long name starts on the row above: its second one is lowercase. The grapes of a wine can
    have the price of a glass, "/MERLOT/   0,125   450,00", which such a menu lists again.

    Yields:
        The dishes in menu order.
    """
    before = ""
    for line in lines:
        if hit := _SPACED_PRICE.fullmatch(line.text):
            row = hit[1]
            name = f"{before} {row}" if row[0].islower() else row
            price = int(re.sub(r"\D", "", hit[2]))
            yield Dish(name=clean(name), price=price, size=size_in(row))
        before = line.text


def portions_in_row(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a PDF with "Ćevapi   200/300g   430/650 din" or "Pasulj 400g   400 din".

    Yields:
        One dish per price.
    """
    for line in lines:
        if hit := _PORTIONS_IN_ROW.fullmatch(line.text):
            weights = _TWO_WEIGHTS.search(hit[1])
            name = clean(_PORTION_WORD.sub("", hit[1][: weights.start()] if weights else hit[1]))
            sizes = [f"{weight} g" for weight in weights.groups()] if weights else [size_in(hit[1])]
            for price, size in zip(hit[2].split("/"), sizes, strict=True):
                yield Dish(name=name, price=_number(price), size=size)


def category_below(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read "Tuna 350/550g" in a heading, what is in it, "690/840 din", and its section below.

    Yields:
        One dish per price.
    """
    name = ""
    for line, following in pairwise(lines):
        if line.heading:
            name = line.text
        elif name and (hit := _PRICES_THEN_CATEGORY.fullmatch(line.text)):
            weights = _TWO_WEIGHTS.search(name)
            sizes = [f"{weight} g" for weight in weights.groups()] if weights else [None]
            for price, size in zip(hit[1].split("/"), sizes, strict=True):
                yield Dish(
                    name=clean(name[: weights.start()] if weights else name),
                    price=_number(price),
                    size=size,
                    section=following.text,
                )


def category_and_price(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a dish in a heading, and "Burgeri 1.090,00 рсд" below: its categories and its price.

    New dishes are marked for a while: "(novo) Panino" and "(novo i posno) Tuna baget".
    Of two prices, the first is the regular one, and the other is for a sale.

    Yields:
        One dish per price.
    """
    for above, line in pairwise(lines):
        if above.heading and (hit := _CATEGORY_PRICE.fullmatch(line.text)):
            name = re.sub(r"\(novo\)|(?<=\()novo i ", "", above.text)
            yield Dish(name=clean(name), price=_number(hit[1] or hit[2]), size=size_in(name))


def variants(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a dish in a heading, then "650 DIN" or one price for each kind of meat.

    Drinks are a name, "0,25" and "250", each on its own line.

    Yields:
        One dish per price.
    """
    name = ""
    for at, line in enumerate(lines):
        hit = _VARIANT_PRICE.fullmatch(line.text) if at else None
        if hit is None:
            name = line.text if line.heading else name
            continue
        above = lines[at - 1]
        size: str | None = None
        if above.heading:
            dish = above.text
        elif _MEASURE.fullmatch(above.text):
            dish = lines[at - 2].text
            size = None if above.text.endswith("GR") else size_in(above.text)
        else:
            dish = f"{name} ({above.text.lower()})"
        yield Dish(name=clean(dish[:1].upper() + dish[1:]), price=_number(hit[1]), size=size)


def _split_name(name: str) -> list[str]:
    """Name both dishes of "Pasulj posni/sa slaninom": "Pasulj posni" and "Pasulj sa slaninom".

    Returns:
        The two names, or none when the name has no such choice.
    """
    first, _, second = name.partition("/")
    return [first, f"{first.rpartition(' ')[0]} {second}"] if second else []


def portions_below(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a dish in a heading, "550/950", and "200gr/400gr" below.

    "550/950 - 640/1.040" has a second line of portions, "Sa kajmakom: 250gr/500gr". Two prices with
    one weight are the two dishes of a name with a choice; the weight is that of the first. The
    site's older layout has rows: "|| Čvarci 100gr. – 200,00".

    Yields:
        One dish per price.
    """  # noqa: RUF002 - the dash as on the site
    name = ""
    for at, line in enumerate(lines):
        if hit := _ROW_WITH_DASH.fullmatch(line.text):
            row = re.sub(r"(?<=\d)\.(?=gr)", "", hit[1])  # "200.gr"
            old_name = _NAME_END.split(row)[0]
            yield Dish(name=clean(old_name), price=_number(hit[2]), size=size_in(row))
        elif line.heading:
            name = re.sub(r"^\d+\.", "", line.text)
        elif name and _PORTION_PRICES.fullmatch(line.text):
            rest = [*lines[at + 1 :], Line(text="")]
            for prices, below in zip(line.text.split(" - "), rest, strict=False):
                label, _, weights = below.text.rpartition(": ")
                dish = name if label in {"", "Standard"} else f"{name} {label.lower()}"
                amounts = prices.split("/")
                portions = weights.split("/")
                choice = _split_name(dish) if len(portions) < len(amounts) else []
                portions += [""] * len(choice[1:])
                names = choice or [dish] * len(amounts)
                for each, price, weight in zip(names, amounts, portions, strict=False):
                    yield Dish(name=clean(each), price=_number(price), size=size_in(weight))


def sizes_in_heading(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read "Krilca 300/500g" in a heading and "350 / 650 rsd" below.

    A dish without a weight in its name can have it below the price: "250g, kečap".

    Yields:
        One dish per price.
    """
    for heading, below, about in zip(lines, lines[1:], [*lines[2:], Line(text="")], strict=False):
        prices = _PRICES.match(below.text)
        if not heading.heading or prices is None:
            continue
        amounts = prices[0].split(" / ")
        sizes = _SIZES.search(heading.text)
        weights = sizes[1].split("/") if sizes else re.findall(r"^\d+(?=g,)", about.text) or [""]
        name = clean(heading.text[: sizes.start()] if sizes else heading.text)
        for price, weight in zip(amounts, weights, strict=False):
            yield Dish(name=name, price=int(price), size=size_in(f"{weight} g"))


def price_columns(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read tables: "Pizza Sastojci M L XL", then a dish, what is in it, and "300 RSD" per column.

    A dash stands for a size that there is not. "1550 / 2500* RSD" in the last column means that all
    prices of the row belong one column further left. Below "Cena" only that column counts, also
    when sizes follow, and two prices in it are the two dishes of a name with a choice.

    Yields:
        One dish per price.
    """
    labels: Sequence[str] = ()
    about: list[str] = []
    cells: list[Sequence[str]] = []
    for line in [*lines, Line(text="", heading=True)]:
        price = _COLUMN_PRICE.fullmatch(line.text)
        if price and about and (len(about) > 1 or price[1]):
            cells.append(price[1].split(" / ") if price[1] else ())
            continue
        if cells:
            yield from _columns_of(about, labels, cells)
            about = []
            cells = []
        if line.heading:
            labels = ()
            about = []
        elif hit := _SIZE_COLUMNS.fullmatch(line.text):
            labels = [str(label) for label in hit[1].split()]
            about = []
        elif labels:
            about.append(line.text)


def _columns_of(
    about: Sequence[str], labels: Sequence[str], cells: Sequence[Sequence[str]]
) -> Iterator[Dish]:
    name, *rest = about
    size = size_in(" ".join(rest))
    if labels == ["Cena"]:
        name = re.sub(r"\s*/\s*", "/", name)
        choice = _split_name(name) if len(cells[0]) > 1 else []
        for each, price in zip(choice or [name] * len(cells[0]), cells[0], strict=False):
            yield Dish(name=clean(each), price=int(price), size=size)
        return
    prices = [price for cell in cells for price in cell or [""]]
    if len(prices) > len(labels):
        prices = [price for price in prices if price]
    for label, price in zip(labels, prices, strict=False):
        if price:
            yield Dish(name=f"{clean(name)} {label}", price=int(price))


def price_after_size(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read "Sweet Potato 250g410 RSD", and "Double2×70 g710 RSD" below a burger in a heading.

    The heading can end in a badge, such as "Bestseller". The lowest price, "Od570 RSD", is there
    twice.

    Yields:
        One dish per price.
    """  # noqa: RUF002 - the sign as on the site
    burger = ""
    for line in lines:
        if line.heading:
            burger = _BADGE.sub("", line.text)
        elif (hit := _GLUED_RSD.fullmatch(line.text)) and hit[1] != "Od":
            patties = _PATTIES.fullmatch(hit[1])
            name = f"{burger} {patties[1].lower()}" if patties else hit[1]
            yield Dish(
                name=clean(name),
                price=_number(hit[2]),
                size=None if patties else size_in(hit[1]),
            )


def _sizes_at_end(name: str) -> tuple[str, list[str]]:
    """Split "Kobasica 150gr / 300gr", "Pivo 0.3 / 0.5 / 1l" and "Rosa 0.75".

    Returns:
        The name and its sizes, each with a unit.
    """
    hit = _SIZES_AT_END.search(name)
    if not hit:
        return name, []
    sizes = hit[1].split(" / ")
    unit = sizes[-1].lstrip("0123456789.") or "l"
    return name[: hit.start()], [f"{size.removesuffix(unit)}{unit}" for size in sizes]


def price_and_sale(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read "Tost 320 RSD 290 RSDhleb, sir", where the second price is for a sale.

    Several sizes have " / " between them, and so have their prices. A beer is a heading, with
    "360 rsd / 450 rsd" for a small and a large one, or "0.33l / 560 RSD", in the next.

    Yields:
        One dish per price.
    """
    beer = ""
    for line in lines:
        found = _SIZE_AND_PRICE.findall(line.text)
        if line.heading and found:
            name, sizes = _sizes_at_end(beer)
            sizes = sizes or [size for size, _ in found if size]
            prices = [price for _, price in found]
            small_and_large = len(prices) == 2 and not sizes
            names = [f"{name} malo", f"{name} veliko"] if small_and_large else [name] * len(prices)
        elif line.heading:
            beer = line.text
            continue
        elif hit := _PRICE_AND_SALE.fullmatch(line.text):
            name, sizes = _sizes_at_end(hit[1].removesuffix("Novo"))
            prices = re.findall(r"\d+", hit[2])
            names = [name] * len(prices)
        else:
            continue
        for each, price, size in zip(names, prices, sizes or [""] * len(prices), strict=True):
            yield Dish(name=clean(each), price=int(price), size=size_in(size))


def prices_in_headings(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read headings only: "Giros", "350g / 450g" and "480 RSD / 680 RSD".

    A name can have a choice instead: "Pomfrit (mali / veliki)", "Nuggetsi (6/9 kom)".

    Yields:
        One dish per price.
    """
    name = ""
    weights: Sequence[str] = ()
    for line in lines:
        if not line.heading:
            continue
        if hit := _WEIGHTS_LINE.fullmatch(line.text):
            weights = [str(weight) for weight in hit.groups() if weight]
        elif hit := _RSD_PRICES.fullmatch(line.text):
            choice = _CHOICE.fullmatch(name) if hit[2] else None
            for at, price in enumerate(filter(None, hit.groups())):
                each = (
                    f"{choice[1]} ({choice[2 + at].strip().lower()}{choice[4] or ''})"
                    if choice
                    else re.sub(r"\s*/\s*", "/", name)
                )
                size = size_in(weights[at]) if weights else None
                yield Dish(name=clean(each), price=int(price), size=size)
        else:
            name = line.text
            weights = ()


def portion_headings(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a dish in a heading, "650.00дин", and "300g" in a heading.

    With several portions, each has a heading with its price: "10kom/300g590.00дин". A price above
    them is that of one of them.

    Yields:
        One dish per price.
    """
    name = ""
    dish: Dish | None = None
    for line in [*lines, Line(text="", heading=True)]:
        hit = _DINAR_LINE.fullmatch(line.text)
        if hit and name:
            price = int(hit[2].replace(",", ""))
            if line.heading:
                dish = None
                yield Dish(name=name, price=price, size=size_in(hit[1]))
            else:
                dish = Dish(name=name, price=price)
        elif line.heading:
            if dish:
                yield (
                    replace(dish, size=size_in(line.text))
                    if _AMOUNT_LINE.fullmatch(line.text)
                    else dish
                )
                dish = None
            name = clean(line.text)


def named_sizes(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read pizzas in a heading, with "Mala 26 · Srednja 36 · Porodična 46710 - 860 - 1350" below.

    Yields:
        One dish per price, named after its size.
    """
    name = ""
    for line in lines:
        if line.heading:
            name = clean(line.text)
        elif hit := _THREE_SIZES.fullmatch(line.text):
            for label, price in ((hit[1], hit[4]), (hit[2], hit[5]), (hit[3], hit[6])):
                yield Dish(name=f"{name} {label.lower()}", price=int(price))
        elif one := re.fullmatch(r"Jedna veličina(\d{3,4})", line.text):
            yield Dish(name=name, price=int(one[1]))


def heading_or_line(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a dish in a heading, what is in it, and only "1130" or "820rsd".

    Below the title of a section, a drink can also be a line: "Fanta", then "0.25l/270". The
    title can have the size of all its drinks. A price in a heading is the one for delivery.

    Yields:
        The dishes in menu order.
    """
    title = lines[0].text if lines else ""
    name = above = ""
    for line in lines[1:]:
        hit = _LAST_PRICE.fullmatch(line.text)
        if line.heading:
            name = name if hit else line.text
        elif hit:
            portion = _PORTION_LINE.fullmatch(above)
            size = size_in(hit[1] or name) or size_in(portion[1] if portion else title)
            yield Dish(name=clean(name or above), price=_number(hit[2]), size=size)
        above = line.text


def price_in_heading(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a dish and its price, "560,00 din.", in a heading each, with the rest between them.

    An online shop has a heading and a price for each choice, "300 g", "MALA" or "1/2 WAFL".
    There the button below the price says "Naruči" instead of "Dodaj u korpu".

    Yields:
        One dish per price.
    """
    dish = ""
    headings: list[str] = []
    about: list[str] = []
    for line, following in zip_longest(lines, lines[1:]):
        hit = _PRICE_LINE.fullmatch(line.text) if line.heading else None
        if line.text == "Odaberite dodatke":
            headings = []
        elif hit is None and line.heading:
            headings.append(re.sub(r"\s*/ .*", "", line.text).replace("``", '"'))
            about = []
        elif hit is None:
            about.append(line.text)
        elif headings:
            name = choice = headings[-1]
            size = size_in(" ".join([name, *about]))
            if following and following.text == "Naruči":
                dish = headings[-2] if len(headings) > 1 else dish
                if size:
                    name = dish
                elif choice.split()[-1] not in dish.split():
                    name = f"{dish} {choice.lower().replace('porodicna', 'porodična')}"
            yield Dish(name=clean(name), price=_number(hit[1]), size=size)
            headings = []


def whole_and_half(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a dish in a heading, and "410 RSD", or "280 RSD – 380 RSD" for half and a whole one.

    The line above tells which portions the dish has. With both of them but one price, the other
    is sold out and nothing tells which, so the dish is left out.

    Yields:
        One dish per price; the whole portion has only the name of the dish.
    """  # noqa: RUF002 - the dash as on the site
    name = before = ""
    both = False
    for line in lines:
        if line.heading:
            name = clean(line.text)
            both = before == "Cela porcija, Pola porcije"
        elif name and (hit := _RANGE.fullmatch(line.text)) and (hit[1] or not both):
            yield Dish(name=name, price=int((hit[2] or hit[3]).replace(" ", "")))
            if hit[1]:
                yield Dish(name=f"{name} (pola porcije)", price=int(hit[1].replace(" ", "")))
        before = line.text


def standard_and_family(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a pizza in a heading and "950 din 1.800 din" for the standard and the family one.

    Other dishes have one price, or a line for each filling: "Nutella, plazma - 350 din".

    Yields:
        One dish per price.
    """
    name = ""
    size: str | None = None
    for line in lines:
        if line.heading:
            name = clean(line.text)
            size = size_in(line.text)
        elif hit := _TWO_PRICES.fullmatch(line.text):
            labels = (" standardna", " porodična") if hit[2] else ("",)
            for label, price in zip(labels, (hit[1], hit[2]), strict=False):
                number = int(re.sub(r"[.,]", "", price))
                yield Dish(name=f"{name}{label}", price=number, size=size)
        elif hit := _FILLING.fullmatch(line.text):
            yield Dish(name=f"{name}: {hit[1]}", price=int(hit[2]))
        elif line.text.startswith("("):  # "(porcija od 150g)"
            size = size_in(line.text)


def _din_below(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read "Kajmak", "550din" and "200g", with notes in brackets anywhere.

    Yields:
        The dishes in menu order.
    """
    name = ""
    note = False
    for line, following in zip_longest(lines, lines[1:]):
        if note or line.text.startswith("("):
            note = ")" not in line.text
        elif hit := _DIN_LINE.fullmatch(line.text):
            portion = _SIZE_FIRST.match(following.text) if following else None
            size = size_in(portion[0]) if portion else size_in(name)
            yield Dish(name=clean(name), price=int(hit[1]), size=size)
        elif not _SIZE_FIRST.match(line.text):
            name = line.text


def _prices_first(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read "170 220", then "Pljeskavica 150 gr / 200 gr", and drinks such as "Ouzo 0,03130".

    Yields:
        One dish per price.
    """
    for line, following in zip_longest(lines, lines[1:]):
        if line.heading:
            continue
        if _PRICES_ABOVE.fullmatch(line.text) and following:
            sizes = [size_in(size) for size in _ALL_SIZES.findall(following.text)]
            for price, size in zip_longest(line.text.split(), sizes):
                if price:
                    yield Dish(name=clean(following.text), price=int(price), size=size)
        elif hit := _GLUED_DRINK.fullmatch(line.text):
            size = size_in("1 l" if hit[2] == "1/1" else f"{hit[2]} l")
            yield Dish(name=clean(hit[1]), price=int(hit[3]), size=size)


def price_on_its_own(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a menu whose layouts all had the price on a line of its own.

    It is "480 RSD" below the dish now. Before that it was "480din", with the portion below, and
    at first only "350" above the dish.

    Returns:
        The dishes in menu order.
    """
    if any(_DIN_LINE.fullmatch(line.text) for line in lines):
        return _din_below(lines)
    if any(_PRICE_LINE.fullmatch(line.text) for line in lines):
        return price_below(lines)
    return _prices_first(lines)


def _words(text: str) -> str:
    """Drop what is left of icons, frames and photos: bits without a word.

    Returns:
        The text between the first and the last word or number.
    """
    parts = text.split()
    while parts and not _REAL.search(parts[0]):
        parts.pop(0)
    while parts and not _REAL_END.search(parts[-1]):
        parts.pop()
    return " ".join(parts)


def _prices(lines: Sequence[Line]) -> list[re.Match[str] | None]:
    """Find the price on each line that has one.

    Returns:
        One entry per line. Where most prices say "дин", other numbers are portions.
    """
    hits = [None if line.heading else price_in(line.text, odd=line.odd_price) for line in lines]
    dinars = [
        hit if hit and _DINARS.match(line.text, hit.end()) else None
        for line, hit in zip(lines, hits, strict=True)
    ]
    return dinars if sum(map(bool, dinars)) > sum(map(bool, hits)) / 2 else hits


def from_picture(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a menu that was a picture: a dish with its price on the same row, or on one below.

    The price can also stand first. When the larger portion has a price too, it stands alone right
    above. The amount is with the dish, or at the end of what is in it: "I PITA HLEB, 430GR".

    Yields:
        One dish per price.
    """
    block: list[str] = []
    dish: Dish | None = None
    sized = False
    larger: int | None = None
    for line, hit in zip(lines, _prices(lines), strict=True):
        if line.heading:
            block = []
            larger, sized = None, True
            continue
        if hit is None:
            block.append(line.text)
            if dish and not sized and (size := size_in(line.text)) and size.endswith(" g"):
                dish = replace(dish, size=size)  # the last one, the first can be of the meat alone
            continue
        if dish:
            yield dish
            dish = None
        around = without_price(line.text, odd=line.odd_price)
        rest = _words(around)
        names = (
            [rest]
            if _REAL.search(re.sub(r"\(.*", "", rest))
            else [*filter(None, map(_words, block))]
        )
        price = _number(hit[1].replace(",", "."))
        if names:
            size = size_in(" ".join([around, *names]))
            if size and _NO_SIZE.fullmatch(size):
                size = None
            sized = size is not None
            name = clean(_PORTION_WORD.sub("", names[0]))
            if larger and larger > price:  # else the price of a dish whose name was not read
                yield Dish(name=name, price=larger)
                name += " (manja)"
            dish = Dish(name=name, price=price, size=size)
        larger = None if names else price
        block = []
    if dish:
        yield dish


def price_over_name(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read "350 RSD", then "Pileći batak 250g". What is in it can stand right of the price.

    It then goes on below, before the name, which is in capitals: "KNAPP! PIVSKI WRAP". Extras
    have the price on their row: "slanina   50 RSD".

    Yields:
        The dishes in menu order.
    """
    price: int | None = None
    described = False
    for line in lines:
        if hit := _PRICE_LEFT.fullmatch(line.text):
            price, described = _number(hit[1]), hit[2] is not None
        elif price is None:
            if hit := _PRICE_FAR_RIGHT.fullmatch(line.text):
                yield Dish(name=clean(hit[1]), price=_number(hit[2]), size=size_in(hit[1]))
        elif not described or _CAPITALS.match(line.text):
            yield Dish(name=clean(line.text), price=price, size=size_in(line.text))
            price = None


def _with_allergens(text: str, prices: Sequence[str]) -> Iterator[Dish]:
    name = _ALLERGENS.sub("", _SMALL_AND_LARGE.sub("", text.removesuffix(" VEGE!")))
    name = re.sub(r"\s*/\s*", " / ", name)
    if len(prices) == 1:
        yield Dish(name=clean(name), price=_number(prices[0]), size=size_in(name))
        return
    portions = _ONE_PORTION.findall(name)
    if len(portions) == len(prices):
        options = [(name, size_in(portion)) for portion in portions]
    elif _ONE_OR_MORE.search(name):
        options = [(_ONE_OR_MORE.sub(rf"\{group}", name), None) for group in (1, 2)]
    else:
        options = [(f"{name} (mala)", None), (f"{name} (velika)", None)]
    for (option, size), price in zip(options, prices, strict=True):
        yield Dish(name=clean(option), price=_number(price), size=size)


def with_allergens(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a PDF with "PASULJ A, L   625, 00", where a row can have two dishes.

    The letters are allergens, but not in "Petica M   5 kom   595, 00". Two prices are for the two
    portions in the name, for "1 ili 2", or for a small and a large one, "M / V". A row where a
    price has no name before it, "+ 50,00   + 220,00", lists extras or belongs to a picture.

    Yields:
        One dish per price.
    """
    for line in lines:
        rest = _CENTS_PRICES.split(line.text)[::3]
        names = [re.split(r"\s{2,}", text.strip()) for text in rest[:-1]]
        if not all(re.search(r"[^\W\d_]|M ?/ ?V", name[-1]) for name in names):
            continue
        for name, hit in zip(names, _CENTS_PRICES.finditer(line.text), strict=True):
            amount = re.fullmatch(r"\d+ kom|M ?/ ?V", name[-1])
            text = " ".join(name[-2:] if amount else name[-1:])
            yield from _with_allergens(text, [price for price in hit.groups() if price])


def labelled_price(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read "Price1,000.00 RSD" or "Cena: 180 RSD 100g" below a dish in a heading.

    What is in the dish, or its portion, stands between them, sometimes in more headings. So the
    first heading after a price is the dish. At the start, a title is the section's when a line
    without a portion and then another heading follow it.

    Yields:
        The dishes in menu order.
    """
    name = ""
    portion: str | None = None
    described = False
    for at, line in enumerate(lines):
        if hit := _LABELLED_PRICE.fullmatch(line.text):
            price = int(re.sub(r"[.,]", "", hit[1]))
            yield Dish(name=clean(name), price=price, size=size_in(hit[2] or "") or portion)
            name, portion, described = "", None, False
        elif line.heading:
            name = line.text if described else name or line.text
            described = False
        else:
            portion = portion or size_in(line.text)
            described = described or (at == 1 and portion is None)


def by_diameter(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a number, a dish in a heading, and "840 din", for pizzas below "33" and "cm".

    Yields:
        One dish per price.
    """
    name = ""
    for at, line in enumerate(lines):
        if line.heading and at and re.fullmatch(r"\d{1,2}", lines[at - 1].text):
            name = line.text
        elif hit := _DIAMETER_PRICE.fullmatch(line.text):
            across = f" {lines[at - 2].text} cm" if lines[at - 1].text == "cm" else ""
            yield Dish(name=f"{clean(name)}{across}", price=_number(hit[1]))


def glued_at_end(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read "ČAJ / TEA180,00", with a portion or the strength of a beer before the price.

    Yields:
        The dishes in menu order.
    """
    for line in lines:
        if hit := _GLUED_AT_END.fullmatch(line.text):
            name = _STRENGTH.sub("", hit[1])
            yield Dish(name=clean(name), price=_number(hit[2]), size=size_in(name))


def _piece_and_whole(prices: Iterable[int], *, repeated: bool) -> list[tuple[int | None, int]]:
    pairs: list[tuple[int | None, int]] = []
    last = 0
    for price in prices:
        if repeated and price == last:
            continue
        if pairs and pairs[-1] == (None, last) and price > _WHOLE * last:
            pairs[-1] = (last, price)
        else:
            pairs.append((None, price))
        last = price
    return pairs


def piece_and_whole(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read "1. SIR ... 1/4 170 din 1/1 850 din", a section with prices for a piece and a whole.

    The text of such a PDF has the prices before, after or between the names, and some rows twice,
    but always in the same order. So names and prices are paired by their order.

    Yields:
        One dish per price.

    Raises:
        ValueError: When there are more prices than names or fewer, so that they cannot be paired.
    """
    names: list[str] = []
    across = ""
    for line in lines:
        if hit := _ACROSS.search(line.text):
            across = f" {hit[1]} cm"
        elif hit := _NUMBERED_NAME.match(line.text):
            name = clean(hit[1]) + across
            names += [name] if name not in names[-1:] else []
    names = names or [clean(line.text) for line in lines[:1]]
    prices = [int(hit) for line in lines for hit in _DIN_PRICES.findall(line.text)]
    if not prices:
        return
    once = _piece_and_whole(prices, repeated=True)
    ways = (_piece_and_whole(prices, repeated=False), once, list(dict.fromkeys(once)))
    pairs = next((way for way in ways if len(way) == len(names)), None)
    if pairs is None:
        raise ValueError(f"{len(names)} names do not fit {len(once)} prices: {', '.join(names)}")
    for name, (one, whole) in zip(names, pairs, strict=True):
        yield Dish(name=name, price=whole)
        if one:
            yield Dish(name=f"{name} (komad)", price=one)


READERS: dict[str, Reader] = {
    "from_picture": from_picture,
    "price_below": price_below,
    "slash_sizes": slash_sizes,
    "price_at_end": price_at_end,
    "after_dash": after_dash,
    "one_line": one_line,
    "last_number": last_number,
    "under_heading": under_heading,
    "letter_sizes": letter_sizes,
    "price_between": price_between,
    "name_then_price": name_then_price,
    "with_code": with_code,
    "weight_then_price": weight_then_price,
    "price_above": price_above,
    "price_glued": price_glued,
    "columns": columns,
    "price_over_name": price_over_name,
    "with_allergens": with_allergens,
    "labelled_price": labelled_price,
    "by_diameter": by_diameter,
    "glued_at_end": glued_at_end,
    "piece_and_whole": piece_and_whole,
    "dinars_in_row": dinars_in_row,
    "dots_between": dots_between,
    "side_by_side": side_by_side,
    "name_and_translation": name_and_translation,
    "spaced_digits": spaced_digits,
    "portions_in_row": portions_in_row,
    "category_below": category_below,
    "category_and_price": category_and_price,
    "variants": variants,
    "portions_below": portions_below,
    "sizes_in_heading": sizes_in_heading,
    "price_columns": price_columns,
    "price_after_size": price_after_size,
    "price_and_sale": price_and_sale,
    "prices_in_headings": prices_in_headings,
    "portion_headings": portion_headings,
    "named_sizes": named_sizes,
    "heading_or_line": heading_or_line,
    "price_in_heading": price_in_heading,
    "whole_and_half": whole_and_half,
    "standard_and_family": standard_and_family,
    "price_on_its_own": price_on_its_own,
}


def starts(lines: Sequence[Line], *, plain_titles: bool) -> Iterator[str | None]:
    """Tell which lines can start a part of the menu.

    Those are the headings; in a PDF, which has none, every line without a price. With
    `plain_titles` it is every line.

    Yields:
        For each line its `key`, or None when it is not such a line.
    """
    marked = any(line.heading for line in lines)
    for line in lines:
        starts = line.heading if marked else not line.text[-1].isdigit()
        starts = starts or plain_titles
        yield key(line.text) if starts else None


type _Part = tuple[Kind, str | None, list[Line]]


def menu_parts(lines: Sequence[Line], layout: Layout) -> list[_Part]:
    """Split a menu where a section, the food or the drinks start, and leave out what follows it.

    Returns:
        The lines of each part, with their kind and section.
    """
    reader = READERS[layout.reader]
    sections = layout.sections
    kind = Kind.DRINK if layout.food_starts_at and not layout.drinks_start_at else Kind.FOOD
    section: str | None = None
    parts: list[_Part] = [(kind, section, [])]
    for line, start in zip(lines, starts(lines, plain_titles=layout.plain_titles), strict=True):
        if start is not None:
            if start == layout.ends_at and any(any(reader(part[2])) for part in parts):
                break
            if start in layout.drinks_start_at:
                kind = Kind.DRINK
            elif start in layout.food_starts_at:
                kind = Kind.FOOD
            if sections is not None:
                section = sections.get(start, section)
                if layout.plain_titles and start in sections:
                    line = replace(line, heading=True)  # noqa: PLW2901 - it is one, by what it does
            elif line.heading and not line.text.endswith("."):  # a sentence is a note
                section = section_name(line.text)
            if (kind, section) != parts[-1][:2]:
                parts.append((kind, section, []))
        parts[-1][2].append(line)
    return parts


def read_dishes(lines: Sequence[Line], layout: Layout) -> list[Dish]:
    """Read a menu, with the section of each dish and whether it is food or a drink.

    Returns:
        The dishes in menu order, also those under `LOWEST_PRICE`, without those in `mistakes`.
    """
    reader = READERS[layout.reader]
    dishes = [
        replace(dish, kind=Kind.DRINK if key(dish.section) in layout.drinks_start_at else part_kind)
        if dish.section
        else replace(dish, kind=part_kind, section=part_section)
        for part_kind, part_section, part in menu_parts(lines, layout)
        for dish in reader(part)
    ]
    mistakes = [(dish, layout.mistakes.get(dish.section or "")) for dish in dishes]
    return [
        replace(dish, size=None) if mistake is Mistake.PORTIONS else dish
        for dish, mistake in mistakes
        if mistake is not Mistake.PRICES
    ]
