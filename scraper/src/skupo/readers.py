"""Rules that find dishes and prices in a menu's lines, one per kind of layout."""

import re
from itertools import zip_longest
from typing import TYPE_CHECKING

from skupo.model import Dish, Kind
from skupo.names import clean, key, size_in

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

    from skupo.model import Line

type Reader = Callable[[Sequence[Line]], Iterator[Dish]]

_NUMBER = r"(\d{1,2}\.\d{3}|\d{2,5})"
_PRICE_LINE = re.compile(rf"{_NUMBER}(?:,00|(?:,00)?\s*(?:rsd|рсд|din\.?))", re.IGNORECASE)
_SLASH_PRICES = re.compile(r"\d{2,4}(?:\s*/\s*\d{2,4})*")
_ROW = re.compile(rf"(\S.*?)\s+{_NUMBER},00")
_DASH = re.compile(rf"(.+?) - {_NUMBER} ?дин[.,]?(?: / {_NUMBER}(?: ?дин\.?)?)?")
_LONGEST_NAME = 100  # anything longer is a paragraph about the food
_LOWEST_PRICE = 50  # dinars; menus with less are nearly always missing a digit
_PIZZA_SIZES = ("mala", "srednja", "velika")
_BEER_SIZES = ("300 ml", "500 ml")


def _number(text: str) -> int:
    return int(text.replace(".", ""))


def price_below(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a dish, its description, and a line with only the price.

    Yields:
        The dishes in menu order.
    """
    block: list[str] = []
    for line in lines:
        if line.heading:
            block = []
        elif (hit := _PRICE_LINE.fullmatch(line.text)) is None:
            block.append(line.text)
        else:
            names = [text for text in block if len(text) <= _LONGEST_NAME]
            if names:
                yield Dish(
                    name=clean(names[0]), price=_number(hit[1]), size=size_in(" ".join(block))
                )
            block = []


def slash_sizes(lines: Sequence[Line]) -> Iterator[Dish]:
    """Read a dish followed by one price, or by "small / medium / large".

    Yields:
        One dish per price, named after its size.
    """
    before = ""
    for line in lines:
        if _SLASH_PRICES.fullmatch(line.text) and before:
            prices = [int(price) for price in line.text.split("/")]
            labels = _PIZZA_SIZES if len(prices) > 1 else ("",)
            for label, price in zip(labels, prices, strict=False):
                yield Dish(name=f"{before} {label}".strip(), price=price)
        before = clean(line.text)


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


READERS: dict[str, Reader] = {
    "price_below": price_below,
    "slash_sizes": slash_sizes,
    "price_at_end": price_at_end,
    "after_dash": after_dash,
}


def read_dishes(
    lines: Sequence[Line], reader: str, *, drinks: str | None = None, food: str | None = None
) -> list[Dish]:
    """Read a menu and mark its drinks.

    Args:
        lines: The visible lines of the menu.
        reader: The name of the layout's rule in `READERS`.
        drinks: The line that opens the drinks, as `key` spells it.
        food: The line that opens the food, when the drinks come first.

    Returns:
        The dishes in menu order.
    """
    kind = Kind.DRINK if food is not None else Kind.FOOD
    parts: list[tuple[Kind, list[Line]]] = [(kind, [])]
    for line in lines:
        if key(line.text) == drinks:
            parts.append((Kind.DRINK, []))
        elif key(line.text) == food:
            parts.append((Kind.FOOD, []))
        parts[-1][1].append(line)
    return [
        Dish(name=dish.name, price=dish.price, size=dish.size, kind=part_kind)
        for part_kind, part in parts
        for dish in READERS[reader](part)
        if dish.price >= _LOWEST_PRICE
    ]
