"""The data the scraper works with."""

from dataclasses import dataclass
from enum import StrEnum


class Kind(StrEnum):
    """What a menu item is, so that the website can hide drinks."""

    FOOD = "food"
    DRINK = "drink"


class Origin(StrEnum):
    """Where a copy of a menu came from."""

    SITE = "site"
    ARCHIVE = "archive"


@dataclass(frozen=True, slots=True, kw_only=True)
class Line:
    """One visible line of a menu."""

    text: str
    heading: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class Dish:
    """One priced item, as read from one copy of a menu."""

    name: str
    price: int
    size: str | None = None
    kind: Kind = Kind.FOOD
    section: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class PricePoint:
    """A price (and portion) that applied from `date` until the next point."""

    date: str
    price: int
    size: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Item:
    """A menu item over time. `gone` is the first copy that no longer had it."""

    id: str
    name: str
    kind: Kind
    history: tuple[PricePoint, ...]
    section: str | None = None
    gone: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Copy:
    """One dated copy of a menu that was read."""

    date: str
    origin: Origin


@dataclass(frozen=True, slots=True, kw_only=True)
class Menu:
    """Everything known about one place's menu."""

    copies: tuple[Copy, ...] = ()
    items: tuple[Item, ...] = ()
