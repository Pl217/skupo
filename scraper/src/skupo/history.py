"""Add a new copy of a menu to what is already known, and spot suspicious copies."""

import statistics
from collections import Counter, defaultdict
from dataclasses import replace
from difflib import SequenceMatcher, get_close_matches
from typing import TYPE_CHECKING

from skupo.model import Copy, Dish, Item, Menu, PricePoint
from skupo.names import clean, key, size_in

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from skupo.model import Names, Origin

_FEWEST_LEFT = 0.7  # share of the last copy's dishes that must still be there
_FEWEST_SECTIONS_LEFT = 0.5
_BIGGEST_TYPICAL_CHANGE = 0.35
_BIGGEST_SINGLE_CHANGE = 2.5  # times up or down
_SAME_DISH = (0.5, 4)  # times the last price
_SIMILAR_NAMES = 0.8


def identify(dishes: Iterable[Dish]) -> dict[str, Dish]:
    """Give each dish an id that stays the same from copy to copy.

    A name with several portions gets one id per portion, and one that several sections use for
    different dishes ("Gorgonzola" with chicken and with steak) one per section. Names that
    differ only in a number ("Kraljica 7" and "Kraljica 14", brandies by age) keep it. A name whose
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
        elif len({(key(dish.name, numbers=True), dish.size) for dish in same}) == len(same):
            found |= {
                f"{key(dish.name, numbers=True)} {dish.size or ''}".strip(): dish for dish in same
            }
        else:
            apart = {
                f"{key(d.name, numbers=True)} {d.size or ''}".strip()
                + f" ({key(d.section or '')})": d
                for d in same
            }
            found |= apart if len(apart) == len(same) else {}
    return dict(sorted(found.items(), key=lambda entry: places[entry[1]]))


def _tell_apart(dishes: Sequence[Dish], names: Names) -> dict[int, Dish]:
    """Name the dishes that the menu calls the same but describes or prices differently.

    Their names come from a list in `names`, in the order of the menu, and only when it has as many
    of them. A portion in such a name is the dish's when none was read.

    Returns:
        These dishes by their place in `dishes`.
    """
    same: defaultdict[tuple[str, str], list[int]] = defaultdict(list)
    for at, dish in enumerate(dishes):
        same[dish.section or "", key(dish.name)].append(at)
    result: dict[int, Dish] = {}
    for (section, id_), places in same.items():
        right = names.get(section, {}).get(id_, ())
        if isinstance(right, tuple) and len(right) == len(places):
            for at, name in zip(places, right, strict=True):
                size = dishes[at].size or size_in(name)
                result[at] = replace(dishes[at], name=clean(name), size=size)
    return result


def spell(dishes: Iterable[Dish], menu: Menu, names: Names) -> tuple[list[Dish], list[str]]:
    """Correct the names of dishes that were read from a picture.

    `names` has the right names by section, and there by the id of what is read. The names already
    in the menu count too. A name that is nearly one that no other dish of its section has is
    taken for that one, because the same picture is not read the same way everywhere.

    Returns:
        The dishes in the same order, and the names that may be of another dish instead: those that
        are only nearly the same and have another price.
    """
    dishes = list(dishes)
    apart = _tell_apart(dishes, names)
    known: defaultdict[str, dict[str, str]] = defaultdict(dict)
    prices: defaultdict[tuple[str, str], set[int]] = defaultdict(set)
    for item in menu.items:
        if item.gone is None:
            known[item.section or ""][key(item.name)] = item.name
            prices[item.section or "", item.name].add(item.history[-1].price)
    for section, right in names.items():
        known[section] |= {id_: name for id_, name in right.items() if isinstance(name, str)}
    read = {(dish.section or "", key(dish.name)) for dish in dishes}
    taken = {(section, known[section].get(id_)) for section, id_ in read}
    guessed: dict[tuple[str, str], str] = {}
    result: list[Dish] = []
    doubts: list[str] = []
    for at, dish in enumerate(dishes):
        if at in apart:
            result.append(apart[at])
            continue
        section, id_ = dish.section or "", key(dish.name)
        right = known[section]
        name = right.get(id_, guessed.get((section, id_)))
        if name is None:
            free = [other for other, each in right.items() if (section, each) not in taken]
            close = get_close_matches(id_, free, 1, _SIMILAR_NAMES)
            if close:
                name = guessed[section, id_] = right[close[0]]
                taken.add((section, name))
        if (
            name
            and (section, id_) in guessed
            and dish.price not in (prices[section, name] or {dish.price})
        ):
            doubts.append(f"{dish.name} {dish.price} may not be {name}")
        result.append(replace(dish, name=name) if name else dish)
    return result, doubts


def name_in_full(dishes: Iterable[Dish], names: Names) -> list[Dish]:
    """Give dishes the names in `names`, by section and by the id of what the menu says.

    Some menus have "Mala" and "Velika" below "Pljeskavice", which means nothing in a search.

    Returns:
        The dishes in the same order.
    """
    dishes = list(dishes)
    apart = _tell_apart(dishes, names)
    result: list[Dish] = []
    for at, dish in enumerate(dishes):
        name = names.get(dish.section or "", {}).get(key(dish.name))
        named = replace(dish, name=name) if isinstance(name, str) else dish
        result.append(apart.get(at, named))
    return result


def use_new_names(found: dict[str, Dish], renamed: Mapping[str, str]) -> dict[str, Dish]:
    """Give dishes that an older copy lists under an older name the id they have now.

    Returns:
        The dishes by id. When a copy has both names, they are two dishes and stay apart.
    """
    result: dict[str, Dish] = {}
    for id_, dish in found.items():
        new = renamed.get(id_, id_)
        result[id_ if new in found or new in result else new] = dish
    return result


def problems(menu: Menu, found: dict[str, Dish]) -> list[str]:
    """Look for signs that a copy was read wrongly, for example after a redesign.

    Returns:
        What looks wrong; empty when the copy can be trusted.
    """
    if not found:
        return ["no prices found"]
    on_menu = [item for item in menu.items if item.gone is None and item.photo is None]
    known = {item.id: item.history[-1] for item in on_menu}
    if not known:
        return []
    ratios = {id_: found[id_].price / known[id_].price for id_ in known.keys() & found.keys()}
    result: list[str] = []
    if len(ratios) < _FEWEST_LEFT * len(known):
        result.append(f"only {len(ratios)} of {len(known)} known dishes found")
    sections = {item.section for item in on_menu if item.section}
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


def swapped(menu: Menu, found: dict[str, Dish]) -> list[str]:
    """Look for dishes of a picture that may only have been read under another name.

    Returns:
        The missing dishes with a new one in the same section for the same price.
    """
    known = {item.id for item in menu.items}
    new = {(d.section, d.price): d.name for id_, d in found.items() if id_ not in known}
    return [
        f"{name} {price} may be {item.name}"
        for item in menu.items
        if item.gone is None and item.photo is None and item.id not in found
        for price in [item.history[-1].price]
        if (name := new.get((item.section, price)))
    ]


def mixed_up(menu: Menu, dishes: Sequence[Dish], names: Names) -> list[str]:
    """Look for dishes with the same name that a list in `names` may no longer tell apart.

    Such a list goes by the order of the menu. After a change there, one dish would get the price
    of another. When the last copy did not have all of them, there is nothing to mix up.

    Returns:
        What is different in the menu now.
    """
    last = {
        (item.section or "", item.name): item.history[-1].price
        for item in menu.items
        if item.gone is None
    }
    result: list[str] = []
    for section, given in names.items():
        for id_, right in given.items():
            now = [d.price for d in dishes if (d.section or "", key(d.name)) == (section, id_)]
            before = [last.get((section, clean(name))) for name in right]
            if isinstance(right, str) or not now or None in before:
                continue
            if len(now) != len(right):
                result.append(f"{id_}: stands for {len(right)} dishes, but the menu has {len(now)}")
            elif now != before and Counter(now) == Counter(before):
                result.append(f"{id_}: the dishes with this name may be in another order")
    return result


def _seen(item: Item, dish: Dish, date: str) -> Item:
    item = replace(
        item, name=dish.name, kind=dish.kind, section=dish.section, gone=None, photo=None
    )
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


def connect(menu: Menu, renamed: Mapping[str, str]) -> Menu:
    """Join the histories of saved items that turned out to be one dish under two names.

    Returns:
        The menu with each such dish once, under its new id.
    """
    items = {item.id: item for item in menu.items}
    for old, new in renamed.items():
        before, after = items.get(old), items.get(new)
        if before is None:
            continue
        if after is None:
            items[new] = replace(before, id=new)
        elif (last := before.gone or before.photo) and last <= after.history[0].date:
            joined = replace(before, id=new)
            for point in after.history:
                dish = Dish(
                    name=after.name,
                    price=point.price,
                    size=point.size,
                    kind=after.kind,
                    section=after.section,
                )
                joined = _seen(joined, dish, point.date)
            items[new] = replace(joined, gone=after.gone, photo=after.photo)
        else:
            continue
        del items[old]
    return replace(menu, items=tuple(items.values()))


def _alike(old: Item, new: Item) -> bool:
    words = set(old.id.split()), set(new.id.split())
    return (old.kind, old.section) == (new.kind, new.section) and (
        words[0] <= words[1]
        or words[1] <= words[0]
        or SequenceMatcher(None, old.id, new.id).ratio() >= _SIMILAR_NAMES
    )


def maybe_renamed(menu: Menu) -> list[tuple[str, str]]:
    """Find dishes that the last copy may only have renamed, for a person to decide.

    Similar names are no proof: "Omlet sa sirom" and "Omlet sa sunkom" are two dishes.

    Returns:
        Pairs of the old and the new id.
    """
    if menu.copies[-1].last_seen:
        return []  # the last copy changed nothing
    date = menu.copies[-1].date
    new = [item for item in menu.items if item.history[0].date == date]
    return [
        (item.id, other.id)
        for item in menu.items
        if item.gone == date
        for other in new
        if _alike(item, other)
    ]


def _last_day(copy: Copy) -> str:
    return copy.last_seen or copy.date


def add_copy(
    menu: Menu, found: dict[str, Dish], *, date: str, origin: Origin, edited: str | None = None
) -> Menu:
    """Add one copy's dishes. Copies must be added oldest first.

    `edited` is the day the menu says it was last changed. It is kept only when it can be the day
    of the changes in this copy, so after the copy before and not in the future.

    Returns:
        The menu with new prices noted, new dishes added and missing ones marked as gone, unless
        they come from a photo. When nothing of that happened, only the last known copy's
        `last_seen` moves on.

    Raises:
        ValueError: If the copy is older than one that was already added.
    """
    if menu.copies and date < _last_day(menu.copies[-1]):
        raise ValueError(f"{date} is older than the last copy, {_last_day(menu.copies[-1])}")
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
        item if item.gone or item.photo else replace(item, gone=date)
        for id_, item in known.items()
        if id_ not in found
    ]
    earlier = tuple(copy for copy in menu.copies if copy.date != date)
    if earlier and all(date not in {item.gone, item.history[-1].date} for item in items):
        same = replace(earlier[-1], last_seen=date)
        return Menu(copies=(*earlier[:-1], same), items=tuple(items))
    before = _last_day(earlier[-1]) if earlier else ""
    if edited and not before < edited <= date:
        edited = None
    copy = Copy(date=date, origin=origin, edited=edited)
    return Menu(copies=(*earlier, copy), items=tuple(items))
