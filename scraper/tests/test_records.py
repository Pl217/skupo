"""The pages in docs/ are kept by hand: here they are compared with the data and the code."""

import csv
import json
import re
from pathlib import Path

import pytest

from skupo.readers import READERS

_ROOT = Path(__file__).parents[2]
_DOCS = _ROOT / "docs"
_PAGES = [*_ROOT.glob("*.md"), *_DOCS.glob("*.md")]
_PLACES = json.loads((_ROOT / "data/places.json").read_text("utf-8"))
_SITE = "https://pl217.github.io/skupo/?m="


def _part(page: str, title: str) -> str:
    text = (_DOCS / page).read_text("utf-8")
    found = re.search(
        rf"^(#+) {re.escape(title)}\n(.*?)(?=^\1 |\Z)", text, re.MULTILINE | re.DOTALL
    )
    assert found, f"{page} has no part {title}"
    return str(found[2])


def _rows(part: str) -> list[list[str]]:
    # The cells of all rows in the tables, without those of the heads.
    lines = [line.strip("|").split(" | ") for line in part.splitlines() if line.startswith("|")]
    rules = [n for n, cells in enumerate(lines) if cells[0].strip().startswith("---")]
    skip = {*rules, *(n - 1 for n in rules)}
    return [[cell.strip() for cell in cells] for n, cells in enumerate(lines) if n not in skip]


def _codes(part: str) -> list[str]:
    # What stands in backticks in the first column.
    return [code for row in _rows(part) for code in re.findall(r"`(\w+)`", row[0])]


def _anchors(page: Path) -> set[str]:
    titles = re.findall(r"^#+ (.+)$", page.read_text("utf-8"), re.MULTILINE)
    return {re.sub(r"[^\w -]", "", title).lower().replace(" ", "-") for title in titles}


def test_every_place_on_the_site_has_a_row() -> None:
    rows = _rows(_part("places.md", "On the site"))
    listed = {row[0]: row[1] for row in rows}
    assert len(listed) == len(rows)
    assert listed == {
        f"[{place['name']}]({_SITE}{place['slug']})": "Photo"
        if place.get("photos")
        else place.get("source", "Own site")
        for place in _PLACES
    }


def test_a_place_with_photos_has_no_newer_copies() -> None:
    photographed = [place["slug"] for place in _PLACES if place.get("photos")]
    assert photographed
    for slug in photographed:
        menu = json.loads((_ROOT / f"data/menus/{slug}.json").read_text("utf-8"))
        origins = [copy["origin"] for copy in menu["copies"]]
        assert origins[-1] == "photo"
        assert set(origins) <= {"archive", "photo"}


def test_a_place_is_in_one_list_only() -> None:
    titles = ["On the site", "Left out", "Not looked at yet"]
    reasons = {row[0] for row in _rows(_part("places.md", "Left out")) if len(row) == 2}
    names = [
        re.sub(r"\[(.+)\]\(.+\)", r"\1", row[0])
        for title in titles
        for row in _rows(_part("places.md", title))
        if row[0] not in reasons
    ]
    assert sorted(names) == sorted(set(names))


def test_places_are_left_out_for_a_known_reason() -> None:
    rows = _rows(_part("places.md", "Left out"))
    reasons = {row[0] for row in rows if len(row) == 2}
    assert reasons
    assert {row[1] for row in rows if len(row) == 3} == reasons


def test_every_older_copy_has_its_address() -> None:
    with (_DOCS / "older-copies.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    copies = {
        (menu.stem, copy["date"])
        for menu in (_ROOT / "data/menus").glob("*.json")
        for copy in json.loads(menu.read_text("utf-8"))["copies"]
        if copy["origin"] == "archive"
    }
    assert copies
    assert {(row["place"], row["copy_date"]) for row in rows} == copies
    assert {row["read_with_current_settings"] for row in rows} <= {"yes", "no"}
    assert all(row["address"].startswith("https://") for row in rows)


def test_every_reader_is_explained() -> None:
    assert sorted(_codes(_part("adding-a-place.md", "Readers"))) == sorted(READERS)


def test_every_setting_is_explained() -> None:
    titles = ["Basic settings", "Finding the menu", "Sections and drinks", "Other settings"]
    settings = [code for title in titles for code in _codes(_part("adding-a-place.md", title))]
    assert {setting for place in _PLACES for setting in place} <= set(settings)
    fields = {field for place in _PLACES for area in place.get("areas", ()) for field in area}
    assert fields <= set(_codes(_part("adding-a-place.md", "Areas")))


@pytest.mark.parametrize("page", _PAGES, ids=lambda page: page.name)
def test_links_between_pages_lead_somewhere(page: Path) -> None:
    for link in re.findall(r"\]\(([^)\s]+)\)", page.read_text("utf-8")):
        if link.startswith("https://"):
            continue
        name, _, anchor = link.partition("#")
        target = page.parent / name if name else page
        assert target.exists(), link
        assert not anchor or anchor in _anchors(target), link


def test_a_place_read_through_scrape_do_has_one_plain_page() -> None:
    more = {"links", "more_pages", "script_part"}  # not supported there
    agreed = [place for place in _PLACES if place.get("owner_agreed")]
    assert agreed
    assert all(place["refuses_github"] and not more & place.keys() for place in agreed)
