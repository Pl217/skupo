import json
from typing import TYPE_CHECKING

import pytest

from skupo.model import Area, Copy, Item, Kind, Layout, Menu, Mistake, Origin, PricePoint
from skupo.store import Place, load_menu, load_places, save_menu

if TYPE_CHECKING:
    from pathlib import Path

_PLACE = {"slug": "a", "name": "A", "address": "Ulica 1", "url": "https://a.rs", "reader": "r"}


def test_load_places(tmp_path: Path) -> None:
    rows = [
        _PLACE,
        {"slug": "c", "name": "C", "address": "Ulica 1", "photos": True},  # nothing to download
        {
            **_PLACE,
            "slug": "b",
            "drinks_start_at": ["pice"],
            "food_starts_at": ["hleb", "dezerti"],
            "ends_at": "kontakt",
            "sections": {"hleb": "Hleb"},
            "plain_titles": True,
            "mistakes": {"Hleb": "prices"},
            "renamed": {"pica": "bela pica"},
            "dated": True,
            "columns": [[0, 50], [50, 100]],
            "links": ["meni.pdf"],
            "links_host": "b.rs",
            "script_part": ["id:1", "id:9"],
            "script": "latin",
            "areas": [
                {"page": 1, "one_dish": True, "dotted": True, "odd_prices": True, "large": True},
                {"page": 2, "title": "Pice", "columns": [[5, 48.5], [52, 95]], "sizes": False},
            ],
            "names": {"Pice": {"margarila": "Margarita", "fokaca": ["Mala", "Velika"]}},
            "lowest_price": 30,
            "pickup_discount": 20,
            "more_pages": ["https://a.rs/pice"],
            "page_titles": ["Hrana", "Piće"],
            "shown_at": "https://a.rs/jelovnik",
        },
    ]
    (tmp_path / "places.json").write_text(json.dumps(rows), "utf-8")

    assert load_places(tmp_path) == {
        "a": Place(slug="a", name="A", address="Ulica 1", url="https://a.rs", layout=Layout("r")),
        "b": Place(
            slug="b",
            name="A",
            address="Ulica 1",
            url="https://a.rs",
            layout=Layout(
                reader="r",
                drinks_start_at=("pice",),
                food_starts_at=("hleb", "dezerti"),
                ends_at="kontakt",
                sections={"hleb": "Hleb"},
                plain_titles=True,
                mistakes={"Hleb": Mistake.PRICES},
            ),
            renamed={"pica": "bela pica"},
            dated=True,
            columns=[(0, 50), (50, 100)],
            links=("meni.pdf",),
            links_host="b.rs",
            script_part=("id:1", "id:9"),
            script="latin",
            areas=(
                Area(page=1, one_dish=True, dotted=True, odd_prices=True, large=True),
                Area(page=2, box=(5, 0, 48.5, 100), title="Pice", sizes=False),
                Area(page=2, box=(52, 0, 95, 100), title="Pice", sizes=False),
            ),
            names={"Pice": {"margarila": "Margarita", "fokaca": ("Mala", "Velika")}},
            lowest_price=30,
            pickup_discount=20,
            more_pages=("https://a.rs/pice",),
            page_titles=("Hrana", "Piće"),
            shown_at="https://a.rs/jelovnik",
        ),
    }


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ({}, "expected a list"),
        (["a"], "expected an object"),
        ([{**_PLACE, "name": 5}], "name must be text"),
        ([{**_PLACE, "food_starts_at": "hleb"}], "food_starts_at must be a list"),
        ([{**_PLACE, "food_starts_at": [5]}], "food_starts_at must be a list"),
        ([{**_PLACE, "areas": [{"page": 1, "rows": 5}]}], "rows must be a list"),
    ],
)
def test_a_mistake_in_the_places_is_an_error(tmp_path: Path, content: object, message: str) -> None:
    (tmp_path / "places.json").write_text(json.dumps(content), "utf-8")

    with pytest.raises(TypeError, match=message):
        load_places(tmp_path)


@pytest.mark.parametrize("span", [[5], [50, 5], [5, 201], ["5", 50]])
def test_an_area_must_be_on_the_page(tmp_path: Path, span: object) -> None:
    rows = [{**_PLACE, "areas": [{"page": 1, "rows": [span]}]}]
    (tmp_path / "places.json").write_text(json.dumps(rows), "utf-8")

    with pytest.raises(ValueError, match="is not a start and an end in percent"):
        load_places(tmp_path)


def test_a_menu_survives_saving_with_one_item_per_line(tmp_path: Path) -> None:
    (tmp_path / "menus").mkdir()
    point = PricePoint(date="2024-01-01", price=500, size="300 g")
    menu = Menu(
        copies=(
            Copy(date="2024-01-01", origin=Origin.SITE),
            Copy(
                date="2025-01-01", origin=Origin.SITE, edited="2024-12-01", last_seen="2025-03-03"
            ),
        ),
        items=(
            Item(id="gulas", name="Gulaš", kind=Kind.FOOD, section="Kuvana jela", history=(point,)),
            Item(id="pita", name="Pita", kind=Kind.FOOD, photo="2025-01-01", history=(point,)),
            Item(
                id="loza",
                name="Loza",
                kind=Kind.DRINK,
                gone="2025-01-01",
                history=(PricePoint(date="2024-01-01", price=200),),
            ),
        ),
    )

    save_menu(tmp_path, "a", menu)

    assert load_menu(tmp_path, "a") == menu
    lines = (tmp_path / "menus" / "a.json").read_text("utf-8").splitlines()
    assert sum(line.startswith('{"id"') for line in lines) == len(menu.items)


def test_a_place_without_a_menu_file_has_an_empty_menu(tmp_path: Path) -> None:
    assert load_menu(tmp_path, "a") == Menu()


def test_a_price_must_be_a_number(tmp_path: Path) -> None:
    (tmp_path / "menus").mkdir()
    item = {"id": "a", "name": "A", "kind": "food", "history": [{"date": "d", "price": "5"}]}
    (tmp_path / "menus" / "a.json").write_text(json.dumps({"copies": [], "items": [item]}), "utf-8")

    with pytest.raises(TypeError, match="price must be a whole number"):
        load_menu(tmp_path, "a")


def test_pages_of_a_picture_count_from_one(tmp_path: Path) -> None:
    (tmp_path / "places.json").write_text(json.dumps([{**_PLACE, "areas": [{"page": 0}]}]), "utf-8")

    with pytest.raises(ValueError, match="the first page is 1"):
        load_places(tmp_path)


def test_a_part_of_a_script_needs_its_start_and_its_end(tmp_path: Path) -> None:
    rows = [{**_PLACE, "script_part": ["id:1"]}]
    (tmp_path / "places.json").write_text(json.dumps(rows), "utf-8")

    with pytest.raises(ValueError, match="script_part must be two texts"):
        load_places(tmp_path)
