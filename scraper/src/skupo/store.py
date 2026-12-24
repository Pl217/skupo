"""Read and write the project's own data files."""

import json
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from typing import TYPE_CHECKING

from skupo.model import Copy, Item, Kind, Layout, Menu, Origin, PricePoint

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path


@dataclass(frozen=True, slots=True, kw_only=True)
class Place:
    """A restaurant and how to read its menu.

    `renamed` leads from ids that dishes had under an older name to the ids they have now.
    `more_pages` are the other addresses of a menu that is spread over several.
    `page_titles` names each of the pages, `url` first, when they do not say what they list.
    `link` is part of the address of the menu, when `url` is only the page that links to it.
    `dated` tells that the menu says truthfully when it was last edited.
    """

    slug: str
    name: str
    address: str
    url: str
    layout: Layout
    link: str | None = None
    more_pages: Sequence[str] = ()
    page_titles: Sequence[str] = ()
    dated: bool = False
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


def load_places(data: Path) -> dict[str, Place]:
    """Read the list of restaurants.

    Returns:
        The places by slug.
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
            ),
            link=_optional(row, "link"),
            more_pages=_texts(row, "more_pages"),
            page_titles=_texts(row, "page_titles"),
            dated=row.get("dated") is True,
            renamed=_names(row, "renamed") or {},
        )
        for row in rows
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
    history = [_point(point) for point in item.history]
    return {
        "id": item.id,
        "name": item.name,
        "kind": item.kind,
        **section,
        **gone,
        "history": history,
    }


def save_menu(data: Path, slug: str, menu: Menu) -> None:
    """Write a menu with one item per line, so that a price change is a one-line diff."""
    copies = [_copy(copy) for copy in menu.copies]
    items = [json.dumps(_item(item), ensure_ascii=False) for item in menu.items]
    text = f'{{"copies": {json.dumps(copies)},\n"items": [\n' + ",\n".join(items) + "\n]}\n"
    _menu_file(data, slug).write_text(text, "utf-8")
