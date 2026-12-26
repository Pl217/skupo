"""Look at how a menu is read, to find what the reader or its settings miss."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import chain
from typing import TYPE_CHECKING

from skupo.names import key, price_in, without_sizes
from skupo.readers import menu_parts, starts

if TYPE_CHECKING:
    from collections.abc import Collection, Iterator, Sequence

    from skupo.model import Dish, Line
    from skupo.store import Place

_NUMBER = re.compile(
    r"(?<![\d.,/:+-])(\d{1,2}[. ]\d{3}|\d{2,5})(?:[.,]0{1,2})?(?![\d%]|[.,:]\d)"
    r"\s?(rsd|рсд|din|дин)?",
    re.IGNORECASE,
)
_MARKED = 0.5  # share of the prices with a currency, from which on numbers without one are none
_WORD = re.compile(r"[^\W\d_]{2}")
_LONGEST = 100  # characters; a longer line is a paragraph
_FILLER = re.compile(r"(?:\s*[._]){3,}\s*|\s+")


@dataclass(frozen=True, slots=True, kw_only=True)
class Look:
    """One copy of a menu as it was read, before anything is saved.

    `read` are all dishes as the menu names them. `named` are those that are not too cheap to be
    true, with the names from the place's settings. `found` are the ones to save, by id, and
    `wrong` tells why not to save them.
    """

    lines: Sequence[Line]
    read: Sequence[Dish]
    named: Sequence[Dish]
    found: dict[str, Dish]
    wrong: Sequence[str]
    edited: str | None


def _price(number: str, known: set[int]) -> int:
    """Read a number that can be glued to one before it: "Hleb 6 400", or "Ø 36" and "860".

    Returns:
        The price, rather one that some dish has.
    """
    whole = int(re.sub(r"\D", "", number))
    ends = [int(number[at:]) for at in range(1, len(number) - 2) if number[at:].isdigit()]
    return next((price for price in [whole, *ends] if price in known), whole)


def _numbers(
    lines: Sequence[Line], dishes: Sequence[Dish], place: Place
) -> Iterator[tuple[int, int]]:
    if place.script:  # where a portion can look like a price, because its unit was misread
        for at, line in enumerate(lines):
            if hit := price_in(line.text, odd=line.odd_price):
                yield at, int(re.sub(r"\D", "", hit[1]))
        return
    known = {dish.price for dish in dishes}
    found = [
        (at, _price(hit[1], known), hit[2])
        for at, line in enumerate(lines)
        for hit in _NUMBER.finditer(without_sizes(line.text))
    ]
    marked = [number for number in found if number[2]]
    for at, price, _ in marked if len(marked) >= _MARKED * len(dishes) else found:
        if price >= place.lowest_price:
            yield at, price


def _shorten(text: str) -> str:
    """Cut a paragraph down to its start and its prices.

    Returns:
        The text; empty for a paragraph without a currency, whose numbers are hardly prices.
    """
    if len(text) <= _LONGEST:
        return text
    prices = [hit[0] for hit in _NUMBER.finditer(text) if hit[2]]
    return f"{text[:_LONGEST]} … {', '.join(prices)}" if prices else ""


def unread(lines: Sequence[Line], dishes: Sequence[Dish], place: Place) -> list[str]:
    """Find lines with something like a price that no dish has.

    Many dishes cost the same, so both are compared in the order of the menu: as many prices as
    possible are given to a dish, rather to one whose name is on the same line.

    Returns:
        The lines. Some are no prices, but a phone number or a year.
    """
    lines = list(chain.from_iterable(part for _, _, part in menu_parts(lines, place.layout)))
    numbers = list(_numbers(lines, dishes, place))
    spelled = [key(line.text) for line in lines]
    names = [key(dish.name) for dish in dishes]
    # The best score from each number and each dish on.
    best = [[0] * (len(dishes) + 1) for _ in range(len(numbers) + 1)]
    pairs: defaultdict[int, dict[int, int]] = defaultdict(dict)
    for n in reversed(range(len(numbers))):
        at, price = numbers[n]
        for d in reversed(range(len(dishes))):
            score = max(best[n + 1][d], best[n][d + 1])
            if dishes[d].price == price:
                pairs[n][d] = 1000 + (names[d] in spelled[at])
                score = max(score, pairs[n][d] + best[n + 1][d + 1])
            best[n][d] = score
    read: set[tuple[int, int]] = set()
    d = 0
    for n, number in enumerate(numbers):
        while d < len(dishes) and best[n][d] == best[n][d + 1]:
            d += 1
        if d < len(dishes) and best[n][d] == pairs[n].get(d, -1) + best[n + 1][d + 1]:
            read.add(number)
            d += 1
    # Some pages repeat a price on its line, so one dish is enough for all equal ones there.
    missed = sorted({at for at, _ in set(numbers) - read})
    texts = [_FILLER.sub(" ", line.text) for line in lines]
    shown = [
        _shorten(texts[at])
        if at == 0 or _WORD.search(_NUMBER.sub("", texts[at]))
        else f"{texts[at - 1]} | {texts[at]}"
        for at in missed
    ]
    return [text for text in dict.fromkeys(shown) if text]


def skipped(place: Place, look: Look) -> list[Dish]:
    """Find the dishes that were read but would not be saved.

    Returns:
        Those that cost too little to be true, and those with the same name as another dish and
        nothing to tell them apart. A dish that the menu simply lists twice is not one of them.
    """
    names = {key(dish.name) for dish in look.found.values()}
    return [
        *(dish for dish in look.read if dish.price < place.lowest_price),
        *(dish for dish in look.named if key(dish.name) not in names),
    ]


def merged(look: Look) -> list[Dish]:
    """Find the dishes that are saved only once, although several sections have them.

    Returns:
        Those with the same name, portion and price as one in an earlier section. They can be two
        dishes, such as the quince brandies of two distilleries.
    """
    first: dict[tuple[str, str | None, int], str | None] = {}
    return [
        dish
        for dish in look.named
        if first.setdefault((key(dish.name), dish.size, dish.price), dish.section) != dish.section
    ]


def unused(place: Place, look: Look) -> list[str]:
    """Find settings that do nothing for this copy of the menu, such as misspelled ones.

    Returns:
        The settings. Older copies of the menu can still need them.
    """
    layout = place.layout
    known = {
        *starts(look.lines, plain_titles=layout.plain_titles),
        *(key(dish.section or "") for dish in look.read),
    }
    opened = {title for line, title in (layout.sections or {}).items() if line in known}
    settings: dict[str, Collection[str]] = {
        "drinks_start_at": layout.drinks_start_at,
        "food_starts_at": layout.food_starts_at,
        "ends_at": [layout.ends_at] if layout.ends_at else [],
        "sections": layout.sections or {},
        "mistakes": layout.mistakes,
    }
    read = Counter(
        (dish.section or "", key(dish.name))
        for dish in look.read
        if dish.price >= place.lowest_price
    )
    # In a picture, a name also corrects what is only nearly spelled like it.
    named = {(dish.section or "", dish.name) for dish in look.named} if place.script else set()
    return [
        *(
            f'{setting}: "{line}"'
            for setting, given in settings.items()
            for line in given
            if line not in known
            and not (setting == "mistakes" and (line in opened or key(line) in known))
        ),
        *(
            f'names: "{wrong}" in "{section}"'
            + (
                f" stands for {len(right)} dishes, but the menu has {count}"
                if count and isinstance(right, tuple)
                else ""
            )
            for section, names in place.names.items()
            for wrong, right in names.items()
            for count in [read[section, wrong]]
            if (
                count != len(right)
                if isinstance(right, tuple)
                else not count and (section, right) not in named
            )
        ),
        *(["dated: the menu does not say when it was edited"] * (place.dated and not look.edited)),
    ]


def _dish(dish: Dish) -> str:
    return f"{dish.price:>6}  {dish.name}" + (f", {dish.size}" if dish.size else "")


def describe(place: Place, look: Look) -> Iterator[str]:
    """Tell a person what was read from a menu, and then what may be wrong with it.

    Yields:
        The text line by line.
    """
    section: tuple[str | None, str] | None = None
    for dish in look.found.values():
        if (dish.section, dish.kind) != section:
            section = (dish.section, dish.kind)
            yield f"\n{dish.section or 'No section'} ({dish.kind})"
        yield _dish(dish)
    parts = {
        "Lines with a price that no dish has": unread(look.lines, look.read, place),
        "Left out: too cheap to be true, or the same name as another dish": [
            _dish(dish) for dish in skipped(place, look)
        ],
        "Saved once, although several sections have it": [
            f"{_dish(dish)} ({dish.section or 'no section'})" for dish in merged(look)
        ],
        "Settings that do nothing here (older copies may need them)": unused(place, look),
        "Looks wrong, so it would not be saved": look.wrong,
    }
    for title, lines in parts.items():
        yield f"\n{title}: {len(lines) or 'none'}"
        yield from (f"  {line}" for line in lines)
    if place.pickup_discount:
        yield f"\nThe prices above are {place.pickup_discount}% lower than on the menu, for pickup."
    yield f"\n{place.name}: {len(look.found)} dishes and drinks. Nothing was saved."
