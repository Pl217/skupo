"""The data the scraper works with."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


class Kind(StrEnum):
    """What a menu item is, so that the website can hide drinks."""

    FOOD = "food"
    DRINK = "drink"


class Mistake(StrEnum):
    """What the restaurant got wrong in a section of its menu."""

    PRICES = "prices"
    PORTIONS = "portions"


class Origin(StrEnum):
    """Where a copy of a menu came from."""

    SITE = "site"
    ARCHIVE = "archive"
    PHOTO = "photo"  # of a menu, entered by hand


@dataclass(frozen=True, slots=True, kw_only=True)
class Line:
    """One visible line of a menu."""

    text: str
    heading: bool = False
    unsure: bool = False  # its price was hard to read in a picture
    odd_price: bool = False  # its price can end in another digit than 0, also in a picture


type Box = tuple[float, float, float, float]
# The right names of dishes, by section and by what the menu says. Several names are for as many
# dishes that the menu calls the same, in its order.
type Names = Mapping[str, Mapping[str, str | tuple[str, ...]]]


@dataclass(frozen=True, slots=True, kw_only=True)
class Area:
    """A part of a menu that is a picture, such as one of its columns.

    `page` counts through all files of the menu, and `box` is the left, top, right and bottom edge
    in percent of that page.
    """

    page: int
    box: Box = (0, 0, 100, 100)
    title: str | None = None
    one_dish: bool = False  # whose name can take several rows, and which can have two prices
    dotted: bool = False  # whether rows of dots lead to the prices, which are read as words
    sizes: bool = True  # whether the portions are printed clearly enough to read
    odd_prices: bool = False  # whether prices can end in another digit than 0, such as "989"
    large: bool = False  # whether the print is large, which is read better when shown smaller


@dataclass(frozen=True, slots=True)
class Layout:
    """How to read one place's menu. Lines are spelled as `names.key` spells them.

    Attributes:
        reader: The name of the layout's rule in `readers.READERS`.
        drinks_start_at: The lines that open a part with drinks.
        food_starts_at: The lines that open a part with food. A menu starts with food, unless
            only these are given.
        ends_at: The line that ends the menu, when the page repeats it further down. It does
            not count before the first dish.
        sections: The lines that open a section, with the name to show. Left out when every
            heading of the menu opens a section.
        plain_titles: Whether the page shows titles of sections as ordinary lines.
        mistakes: What is wrong in a section, by the name shown for it. A section with wrong prices
            is left out, and wrong portions are dropped.
    """

    reader: str
    drinks_start_at: Sequence[str] = ()
    food_starts_at: Sequence[str] = ()
    ends_at: str | None = None
    sections: Mapping[str, str] | None = None
    plain_titles: bool = False
    mistakes: Mapping[str, Mistake] = field(default_factory=dict)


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
    """A menu item over time.

    `gone` is the first copy that no longer had it. `photo` is the day of the photo that shows it,
    for an item that is not on the menu that the weekly check reads.
    """

    id: str
    name: str
    kind: Kind
    history: tuple[PricePoint, ...]
    section: str | None = None
    gone: str | None = None
    photo: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Copy:
    """The earliest copy of a menu that showed a change; later copies without one are left out.

    `last_seen` is the date of the last copy that was still the same.
    `edited` is the day the menu was last changed, when the menu itself says so and that was after
    the copy before this one: what is new in this copy then applied from that day at the latest.
    """

    date: str
    origin: Origin
    edited: str | None = None
    last_seen: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Menu:
    """Everything known about one place's menu."""

    copies: tuple[Copy, ...] = ()
    items: tuple[Item, ...] = ()
