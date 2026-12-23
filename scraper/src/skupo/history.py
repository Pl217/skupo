"""Add a new copy of a menu to what is already known, and spot suspicious copies."""

import statistics
from collections import defaultdict
from dataclasses import replace
from typing import TYPE_CHECKING

from skupo.model import Copy, Item, Menu, PricePoint
from skupo.names import key

if TYPE_CHECKING:
    from collections.abc import Iterable

    from skupo.model import Dish, Origin

_FEWEST_LEFT = 0.7  # share of the last copy's dishes that must still be there
_FEWEST_SECTIONS_LEFT = 0.5
_BIGGEST_TYPICAL_CHANGE = 0.35
_BIGGEST_SINGLE_CHANGE = 2.5  # times dearer or cheaper
_SAME_DISH = (0.5, 4)  # times the last price


def identify(dishes: Iterable[Dish]) -> dict[str, Dish]:
    """Give each dish an id that stays the same from copy to copy.

    A name with several portions gets one id per portion, and one that several sections use for
    different dishes ("Gorgonzola" with chicken and with steak) one per section. A name whose
    prices cannot be told apart (two different dishes both called "Tonno") is left out:
    following the wrong one would invent a price change.

    Returns:
        The dishes by id, in menu order.
    """
    groups: defaultdict[str, list[Dish]] = defaultdict(list)
    places: dict[Dish, int] = {}
    for place, dish in enumerate(dishes):
        places.setdefault(dish, place)
        name = key(dish.name)
        if name and all((dish.size, dish.price) != (d.size, d.price) for d in groups[name]):
            groups[name].append(dish)
    found: dict[str, Dish] = {}
    for name, same in groups.items():
        if len(same) == 1:
            found[name] = same[0]
        elif len({dish.size for dish in same}) == len(same):
            found |= {f"{name} {dish.size or ''}".strip(): dish for dish in same}
        elif len({(dish.section, dish.size) for dish in same}) == len(same):
            found |= {
                " ".join(
                    [name, *([dish.size] if dish.size else []), f"({key(dish.section or '')})"]
                ): dish
                for dish in same
            }
    return dict(sorted(found.items(), key=lambda entry: places[entry[1]]))


def problems(menu: Menu, found: dict[str, Dish]) -> list[str]:
    """Look for signs that a copy was read wrongly, for example after a redesign.

    Returns:
        What looks wrong; empty when the copy can be trusted.
    """
    if not found:
        return ["no prices found"]
    known = {item.id: item.history[-1] for item in menu.items if item.gone is None}
    if not known:
        return []
    ratios = {id_: found[id_].price / known[id_].price for id_ in known.keys() & found.keys()}
    result: list[str] = []
    if len(ratios) < _FEWEST_LEFT * len(known):
        result.append(f"only {len(ratios)} of {len(known)} known dishes found")
    sections = {item.section for item in menu.items if item.gone is None and item.section}
    left = sections & {dish.section for dish in found.values()}
    if len(left) < _FEWEST_SECTIONS_LEFT * len(sections):
        result.append(f"only {len(left)} of {len(sections)} known sections found")
    if ratios and abs(statistics.median(ratios.values()) - 1) > _BIGGEST_TYPICAL_CHANGE:
        result.append(f"typical price changed {statistics.median(ratios.values()) - 1:+.0%}")
    result += [
        f"{id_}: {known[id_].price} -> {found[id_].price}"
        for id_, ratio in sorted(ratios.items())
        if not 1 / _BIGGEST_SINGLE_CHANGE < ratio < _BIGGEST_SINGLE_CHANGE
    ]
    return result


def _seen(item: Item, dish: Dish, date: str) -> Item:
    item = replace(item, name=dish.name, kind=dish.kind, section=dish.section, gone=None)
    earlier = tuple(point for point in item.history if point.date < date)
    last = earlier[-1] if earlier else None
    lowest, highest = _SAME_DISH
    if last is None or not lowest <= dish.price / last.price <= highest:
        # Menus do not halve a price or raise it fivefold: the name now belongs to something
        # else, such as a side dish, or a bottle instead of a glass. Following it would show
        # a change that never happened.
        start = PricePoint(date=date, price=dish.price, size=dish.size)
        return replace(item, history=(start,))
    # A portion that one copy does not mention has not changed.
    point = PricePoint(date=date, price=dish.price, size=dish.size or last.size)
    changed = (point.price, point.size) != (last.price, last.size)
    history = (*earlier, point) if changed else earlier
    return replace(item, history=history)


def add_copy(menu: Menu, found: dict[str, Dish], *, date: str, origin: Origin) -> Menu:
    """Add one copy's dishes. Copies must be added oldest first.

    Returns:
        The menu with new prices noted, new dishes added and missing ones marked as gone.

    Raises:
        ValueError: If the copy is older than one that was already added.
    """
    if menu.copies and date < menu.copies[-1].date:
        raise ValueError(f"{date} is older than the last copy, {menu.copies[-1].date}")
    known = {item.id: item for item in menu.items}
    items = [
        _seen(known[id_], dish, date)
        if id_ in known
        else Item(
            id=id_,
            name=dish.name,
            kind=dish.kind,
            section=dish.section,
            history=(PricePoint(date=date, price=dish.price, size=dish.size),),
        )
        for id_, dish in found.items()
    ]
    items += [
        item if item.gone else replace(item, gone=date)
        for id_, item in known.items()
        if id_ not in found
    ]
    earlier = tuple(copy for copy in menu.copies if copy.date != date)
    return Menu(copies=(*earlier, Copy(date=date, origin=origin)), items=tuple(items))
