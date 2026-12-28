"""Read and write the project's own data files."""

import json
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from typing import TYPE_CHECKING

from skupo.model import Area, Copy, Item, Kind, Layout, Menu, Mistake, Names, Origin, PricePoint
from skupo.readers import LOWEST_PRICE

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence
    from pathlib import Path


_LAST_ROW = 200  # percent


@dataclass(frozen=True, slots=True, kw_only=True)
class Place:
    """A restaurant and how to read its menu.

    `renamed` leads from ids that dishes had under an older name to the ids they have now.
    `more_pages` are the other addresses of a menu that is spread over several.
    `page_titles` names each of the pages, `url` first, when they do not say what they list.
    `shown_at` is the page for people, when `url` is only a file, such as one of many pictures.
    `links` are parts of the addresses of the menu's files, when `url` is only the page that links
    to them, and `links_host` is where they are when that is another site.
    `script_part` is for a menu in a script of the page: the text it starts with, and the text
    right after it.
    `script` tells how a menu that is a picture is written, "cyrillic" or "latin". Its `areas` are
    then read one by one, and `names` corrects what is misread, by section. For other menus,
    `names` completes names that only make sense below the title of their section.
    `columns` tells where the columns of a PDF are, from left to right in percent of the page.
    `lowest_price` is the lowest one that is not taken for a misread one.
    `pickup_discount` is what the menu of a place without dine-in takes off for pickup, in percent.
    `dated` tells that the menu says truthfully when it was last edited.
    `refuses_github` tells that the site does not show its menu to GitHub's servers.
    `owner_agreed` tells that its owner allowed us in writing to read it from GitHub all the same.
    """

    slug: str
    name: str
    address: str
    url: str
    layout: Layout
    shown_at: str | None = None
    links: Sequence[str] = ()
    links_host: str | None = None
    more_pages: Sequence[str] = ()
    page_titles: Sequence[str] = ()
    script_part: tuple[str, str] | None = None
    dated: bool = False
    refuses_github: bool = False
    owner_agreed: bool = False
    columns: Sequence[tuple[float, float]] = ()
    script: str | None = None
    areas: Sequence[Area] = ()
    lowest_price: int = LOWEST_PRICE
    pickup_discount: int = 0
    names: Names = dataclass_field(default_factory=dict)
    renamed: Mapping[str, str] = dataclass_field(default_factory=dict)


def _rows(value: object) -> list[dict[object, object]]:
    if not isinstance(value, list):
        raise TypeError(f"expected a list, not {value!r}")
    rows: list[dict[object, object]] = []
    for row in value:
        if not isinstance(row, dict):
            raise TypeError(f"expected an object, not {row!r}")
        rows.append(dict(row))
    return rows


def _text(row: dict[object, object], field: str) -> str:
    value = row.get(field)
    if not isinstance(value, str):
        raise TypeError(f"{field} must be text in {row}")
    return value


def _optional(row: dict[object, object], field: str) -> str | None:
    return _text(row, field) if field in row else None


def _texts(row: dict[object, object], field: str) -> tuple[str, ...]:
    values = row.get(field, [])
    if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
        raise TypeError(f"{field} must be a list of texts in {row}")
    return tuple(str(value) for value in values)


def _pair(row: dict[object, object], field: str) -> tuple[str, str] | None:
    match _texts(row, field):
        case ():
            return None
        case (start, end):
            return start, end
        case _:
            raise ValueError(f"{field} must be two texts in {row}")


def _whole(row: dict[object, object], field: str) -> int:
    value = row.get(field)
    if not isinstance(value, int):
        raise TypeError(f"{field} must be a whole number in {row}")
    return value


def _names(row: dict[object, object], field: str) -> dict[str, str] | None:
    if field not in row:
        return None
    names = _rows([row[field]])[0]
    return {str(name): _text(names, str(name)) for name in names}


def _list(row: dict[object, object], field: str) -> list[dict[object, object]]:
    return _rows(row[field]) if field in row else []


def _spans(row: dict[object, object], field: str) -> list[tuple[float, float]]:
    """Read pairs such as [[5, 48], [52, 95]]: from where to where, in percent.

    Returns:
        The pairs; the whole page when the field is missing. In a part of a very long page, rows
        can go on in the next part.

    Raises:
        TypeError: If the field is not a list.
        ValueError: If one of its values is not such a pair.
    """
    if field not in row:
        return [(0, 100)]
    spans = row[field]
    last = _LAST_ROW if field == "rows" else 100
    if not isinstance(spans, list):
        raise TypeError(f"{field} must be a list in {row}")
    result: list[tuple[float, float]] = []
    for span in spans:
        match span:
            case [int() | float() as start, int() | float() as end] if 0 <= start < end <= last:
                result.append((start, end))
            case _:
                raise ValueError(f"{span} in {field} is not a start and an end in percent")
    return result


def _areas(row: dict[object, object]) -> Iterator[Area]:
    """Read a part of a page. With `columns` and `rows` it is a grid, read row by row.

    Yields:
        The areas, all with the same title.

    Raises:
        ValueError: If the page is not counted from 1.
    """
    page = _whole(row, "page")
    if page < 1:
        raise ValueError(f"the first page is 1 in {row}")
    for top, bottom in _spans(row, "rows"):
        for left, right in _spans(row, "columns"):
            yield Area(
                page=page,
                box=(left, top, right, bottom),
                title=_optional(row, "title"),
                one_dish=row.get("one_dish") is True,
                dotted=row.get("dotted") is True,
                large=row.get("large") is True,
                sizes=row.get("sizes") is not False,
                odd_prices=row.get("odd_prices") is True,
            )


def _names_by_section(row: dict[object, object]) -> Names:
    sections = _rows([row.get("names", {})])[0]
    return {
        str(section): {
            str(name): _texts(names, str(name))
            if isinstance(right, list)
            else _text(names, str(name))
            for name, right in names.items()
        }
        for section, given in sections.items()
        for names in _rows([given])
    }


def load_places(data: Path) -> dict[str, Place]:
    """Read the list of restaurants whose menus can be downloaded.

    Returns:
        The places by slug, without those with `photos`: their prices are entered by hand.
    """
    rows = _rows(json.loads((data / "places.json").read_text("utf-8")))
    places = [
        Place(
            slug=_text(row, "slug"),
            name=_text(row, "name"),
            address=_text(row, "address"),
            url=_text(row, "url"),
            layout=Layout(
                reader=_text(row, "reader"),
                drinks_start_at=_texts(row, "drinks_start_at"),
                food_starts_at=_texts(row, "food_starts_at"),
                ends_at=_optional(row, "ends_at"),
                sections=_names(row, "sections"),
                plain_titles=row.get("plain_titles") is True,
                mistakes={
                    section: Mistake(wrong)
                    for section, wrong in (_names(row, "mistakes") or {}).items()
                },
            ),
            shown_at=_optional(row, "shown_at"),
            links=_texts(row, "links"),
            links_host=_optional(row, "links_host"),
            more_pages=_texts(row, "more_pages"),
            page_titles=_texts(row, "page_titles"),
            script_part=_pair(row, "script_part"),
            dated=row.get("dated") is True,
            refuses_github=row.get("refuses_github") is True,
            owner_agreed=row.get("owner_agreed") is True,
            columns=_spans(row, "columns") if "columns" in row else (),
            script=_optional(row, "script"),
            areas=tuple(area for part in _list(row, "areas") for area in _areas(part)),
            lowest_price=_whole(row, "lowest_price") if "lowest_price" in row else LOWEST_PRICE,
            pickup_discount=(_whole(row, "pickup_discount") if "pickup_discount" in row else 0),
            names=_names_by_section(row),
            renamed=_names(row, "renamed") or {},
        )
        for row in rows
        if row.get("photos") is not True
    ]
    return {place.slug: place for place in places}


def _menu_file(data: Path, slug: str) -> Path:
    return data / "menus" / f"{slug}.json"


def load_menu(data: Path, slug: str) -> Menu:
    """Read what is known about one menu.

    Returns:
        The menu, empty for a place that has none yet.
    """
    file = _menu_file(data, slug)
    if not file.exists():
        return Menu()
    raw = _rows([json.loads(file.read_text("utf-8"))])[0]
    return Menu(
        copies=tuple(
            Copy(
                date=_text(row, "date"),
                origin=Origin(_text(row, "origin")),
                edited=_optional(row, "edited"),
                last_seen=_optional(row, "last_seen"),
            )
            for row in _rows(raw.get("copies"))
        ),
        items=tuple(
            Item(
                id=_text(row, "id"),
                name=_text(row, "name"),
                kind=Kind(_text(row, "kind")),
                section=_optional(row, "section"),
                gone=_optional(row, "gone"),
                photo=_optional(row, "photo"),
                history=tuple(
                    PricePoint(
                        date=_text(point, "date"),
                        price=_whole(point, "price"),
                        size=_optional(point, "size"),
                    )
                    for point in _rows(row.get("history"))
                ),
            )
            for row in _rows(raw.get("items"))
        ),
    )


def _copy(copy: Copy) -> dict[str, object]:
    edited = {} if copy.edited is None else {"edited": copy.edited}
    last_seen = {} if copy.last_seen is None else {"last_seen": copy.last_seen}
    return {"date": copy.date, "origin": copy.origin, **edited, **last_seen}


def _point(point: PricePoint) -> dict[str, object]:
    size = {} if point.size is None else {"size": point.size}
    return {"date": point.date, "price": point.price, **size}


def _item(item: Item) -> dict[str, object]:
    section = {} if item.section is None else {"section": item.section}
    gone = {} if item.gone is None else {"gone": item.gone}
    photo = {} if item.photo is None else {"photo": item.photo}
    history = [_point(point) for point in item.history]
    return {
        "id": item.id,
        "name": item.name,
        "kind": item.kind,
        **section,
        **gone,
        **photo,
        "history": history,
    }


def save_menu(data: Path, slug: str, menu: Menu) -> None:
    """Write a menu with one item per line, so that a price change is a one-line diff."""
    copies = [_copy(copy) for copy in menu.copies]
    items = [json.dumps(_item(item), ensure_ascii=False) for item in menu.items]
    text = f'{{"copies": {json.dumps(copies)},\n"items": [\n' + ",\n".join(items) + "\n]}\n"
    _menu_file(data, slug).write_text(text, "utf-8")
