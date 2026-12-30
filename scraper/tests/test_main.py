import json
import os
import runpy
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from skupo import __main__ as program
from skupo import names
from skupo.fetch import FetchError, ScrapeDo
from skupo.model import Area, Line, Origin
from skupo.store import load_menu

if TYPE_CHECKING:
    from skupo.fetch import Get

_ROW = {"address": "Ulica 1", "reader": "price_below"}


@pytest.fixture
def data(tmp_path: Path) -> Path:
    (tmp_path / "menus").mkdir()
    places = [
        {**_ROW, "slug": slug, "name": slug.upper(), "url": f"https://{slug}.rs/"} for slug in "ab"
    ]
    (tmp_path / "places.json").write_text(json.dumps(places), "utf-8")
    return tmp_path


@pytest.fixture
def web(monkeypatch: pytest.MonkeyPatch) -> dict[str, bytes]:
    pages: dict[str, bytes] = {}

    def fake_fetch(url: str, _get: Get) -> bytes:
        if url not in pages:
            raise FetchError(f"{url}: gone")
        return pages[url]

    monkeypatch.setattr(program, "fetch", fake_fetch)
    return pages


def _change_place(data: Path, **fields: object) -> None:
    places = json.loads((data / "places.json").read_text("utf-8"))
    places[0] |= fields
    (data / "places.json").write_text(json.dumps(places), "utf-8")


def _run(data: Path, *arguments: str) -> int:
    return program.main(["--data", str(data), *arguments])


def test_check_saves_what_it_can_and_reports_the_rest(
    data: Path, web: dict[str, bytes], capsys: pytest.CaptureFixture[str]
) -> None:
    web["https://a.rs/"] = "<p>Gulaš</p><p>650 rsd</p>".encode()

    assert _run(data, "check") == 1

    assert [item.name for item in load_menu(data, "a").items] == ["Gulaš"]
    assert load_menu(data, "a").copies[0].origin is Origin.SITE
    assert not (data / "menus" / "b.json").exists()
    assert "b: NOT SAVED, please look: https://b.rs/: gone" in capsys.readouterr().err


@pytest.mark.parametrize(
    "broken", [b"const DATA=[{}];", b"const DATA=[broken];", b"\x1f\x8bbroken"]
)
def test_a_page_that_cannot_be_read_does_not_stop_the_others(
    data: Path, web: dict[str, bytes], capsys: pytest.CaptureFixture[str], broken: bytes
) -> None:
    web["https://a.rs/"] = broken
    web["https://b.rs/"] = "<p>Gulaš</p><p>650 rsd</p>".encode()

    assert _run(data, "check") == 1

    assert [item.name for item in load_menu(data, "b").items] == ["Gulaš"]
    assert "a: NOT SAVED" in capsys.readouterr().err


def test_check_only_the_named_place(data: Path, web: dict[str, bytes]) -> None:
    web["https://a.rs/"] = "<p>Gulaš</p><p>650 rsd</p>".encode()

    assert _run(data, "check", "a") == 0


def _agreed(
    data: Path, monkeypatch: pytest.MonkeyPatch, *pages: bytes | None
) -> list[tuple[str, bool | None]]:
    """Let the owner of the first place agree, and answer with one page after the other.

    Without one, nothing is there.

    Returns:
        What gets opened, and if that is from a home.
    """
    _change_place(data, owner_agreed=True)
    monkeypatch.setenv("SCRAPE_DO_API_KEY", " secret\n")
    asked: list[tuple[str, bool | None]] = []
    answers = iter(pages)

    def fake_fetch(url: str, get: Get) -> bytes:
        from_home = None
        if isinstance(get, ScrapeDo):
            assert get._key == "secret"
            get.credits += 1
            from_home = get._from_home
        asked.append((url, from_home))
        if (page := next(answers, None)) is None:
            raise FetchError(f"{url}: gone")
        return page

    monkeypatch.setattr(program, "fetch", fake_fetch)
    return asked


_GOULASH = "<p>Gulaš</p><p>650 rsd</p>".encode()


@pytest.mark.parametrize("slugs", [[], ["a"]])
def test_only_places_whose_owner_agreed_are_read_with_the_key(
    data: Path, monkeypatch: pytest.MonkeyPatch, slugs: list[str]
) -> None:
    asked = _agreed(data, monkeypatch, *[_GOULASH] * 3)

    assert _run(data, "check", "--agreed", *slugs) == 0
    assert "SCRAPE_DO_API_KEY" not in os.environ  # other programs would get it
    assert asked == [("https://a.rs/", False)]
    assert _run(data, "check") == 0
    assert _run(data, "check", "a") == 0  # on your own computer
    assert asked[1:] == [("https://b.rs/", None), ("https://a.rs/", None)]


@pytest.mark.parametrize("first", [None, b"<p>One moment, please</p>"])
def test_a_menu_that_a_data_center_does_not_get_is_opened_from_a_home(
    data: Path,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    first: bytes | None,
) -> None:
    asked = _agreed(data, monkeypatch, first, _GOULASH)
    report = tmp_path / "report.json"

    assert _run(data, "check", "--agreed", "--report", str(report)) == 0

    assert [from_home for _, from_home in asked] == [False, True]
    assert not json.loads(report.read_text("utf-8"))["open"]
    printed = capsys.readouterr()
    assert "Scrape.do: about 2 credits used" in printed.out
    assert not printed.err


def test_the_key_is_not_used_for_other_places(
    data: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    asked = _agreed(data, monkeypatch)

    with pytest.raises(SystemExit):
        _run(data, "check", "--agreed", "a", "b")
    monkeypatch.setenv("SCRAPE_DO_API_KEY", "")
    with pytest.raises(SystemExit):
        _run(data, "check", "--agreed")

    assert not asked
    said = capsys.readouterr().err
    assert "only for places whose owner agreed" in said
    assert "needs a key in SCRAPE_DO_API_KEY" in said


def test_an_issue_names_the_workflow_that_can_read_the_place(
    data: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _agreed(data, monkeypatch)
    report = tmp_path / "report.json"

    assert _run(data, "check", "--agreed", "--report", str(report)) == 1

    (issue,) = json.loads(report.read_text("utf-8"))["open"]  # not one for each try
    body = issue["body"]
    assert 'choose "update-agreed"' in body
    assert "secret" not in body


def test_an_issue_has_the_reasons_of_both_tries_once(
    data: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    empty = b"<p>One moment, please</p>"
    for pages, reasons in (
        ([empty, None], "no prices found; https://a.rs/: gone"),
        ([empty, empty], "no prices found"),
    ):
        _agreed(data, monkeypatch, *pages)

        assert _run(data, "check", "--agreed") == 1

        assert capsys.readouterr().err == f"a: NOT SAVED, please look: {reasons}\n"


def test_a_place_without_a_menu_to_download_is_refused(
    data: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for arguments in (["check", "a", "photographed"], ["try", "photographed"]):
        with pytest.raises(SystemExit):
            _run(data, *arguments)

        assert "no menu to download for photographed" in capsys.readouterr().err


def test_a_suspicious_copy_is_saved_only_when_trusted(
    data: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    file = tmp_path / "copy"
    file.write_text("<p>Gulaš</p><p>500 rsd</p>", "utf-8")
    assert _run(data, "import", "a", "2024-01-01", str(file)) == 0
    file.write_text("<p>Gulaš</p><p>1500 rsd</p>", "utf-8")

    assert _run(data, "import", "a", "2025-01-01", str(file)) == 1
    assert "a 2025-01-01: NOT SAVED: typical price changed +200%" in capsys.readouterr().err
    assert len(load_menu(data, "a").copies) == 1

    assert _run(data, "--trust", "import", "a", "2025-01-01", str(file)) == 0
    assert [point.price for point in load_menu(data, "a").items[0].history] == [500, 1500]


def test_a_renamed_dish_is_reported_and_joined_once_it_is_confirmed(
    data: Path, web: dict[str, bytes], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    file = tmp_path / "copy"
    file.write_text("<p>Pasta con funghi</p><p>500 rsd</p>", "utf-8")
    _run(data, "import", "a", "2024-01-01", str(file))
    web["https://a.rs/"] = b"<p>Con funghi</p><p>600 rsd</p>"

    assert _run(data, "--trust", "check", "a") == 0
    assert 'a: maybe renamed: "pasta con funghi": "con funghi"' in capsys.readouterr().out
    assert [item.id for item in load_menu(data, "a").items] == ["con funghi", "pasta con funghi"]

    places = json.loads((data / "places.json").read_text("utf-8"))
    places[0]["renamed"] = {"pasta con funghi": "con funghi"}
    (data / "places.json").write_text(json.dumps(places), "utf-8")

    assert _run(data, "check", "a") == 0
    assert "maybe renamed" not in capsys.readouterr().out
    (item,) = load_menu(data, "a").items
    assert [point.price for point in item.history] == [500, 600]


def test_the_day_of_editing_is_kept_only_for_places_that_tell_it_truthfully(
    data: Path, web: dict[str, bytes]
) -> None:
    places = json.loads((data / "places.json").read_text("utf-8"))
    places[0]["dated"] = True
    (data / "places.json").write_text(json.dumps(places), "utf-8")
    page = b"<p>Supa</p><p>200 rsd</p>"
    page += b'<meta property="article:modified_time" content="2024-05-05T10:00:00+00:00" />'
    web.update({"https://a.rs/": page, "https://b.rs/": page})

    assert _run(data, "check") == 0

    assert load_menu(data, "a").copies[0].edited == "2024-05-05"
    assert load_menu(data, "b").copies[0].edited is None


def test_a_menu_can_have_several_pages(data: Path, web: dict[str, bytes], tmp_path: Path) -> None:
    places = json.loads((data / "places.json").read_text("utf-8"))
    places[0] |= {"more_pages": ["https://a.rs/pice"], "dated": True}
    (data / "places.json").write_text(json.dumps(places), "utf-8")
    page = '<meta property="article:modified_time" content="{}T10:00:00+00:00" />'
    page += "<p>{}</p><p>{} rsd</p>"
    food, drinks = tmp_path / "food", tmp_path / "drinks"
    food.write_text(page.format("2024-02-02", "Supa", 200), "utf-8")
    drinks.write_text(page.format("2024-03-03", "Kafa", 100), "utf-8")

    assert _run(data, "import", "a", "2024-04-04", str(food), str(drinks)) == 0
    assert [item.name for item in load_menu(data, "a").items] == ["Supa", "Kafa"]
    assert load_menu(data, "a").copies[0].edited == "2024-03-03"

    web["https://a.rs/"] = food.read_bytes()
    assert _run(data, "check", "a") == 1, "the page with the drinks is gone"

    web["https://a.rs/pice"] = page.format("2025-05-05", "Kafa", 120).encode()
    assert _run(data, "check", "a") == 0
    assert [len(item.history) for item in load_menu(data, "a").items] == [1, 2]


def test_pages_that_do_not_say_what_they_list_can_be_given_titles(
    data: Path, web: dict[str, bytes]
) -> None:
    places = json.loads((data / "places.json").read_text("utf-8"))
    places[0] |= {"more_pages": ["https://a.rs/2"], "page_titles": ["Pice", "Paste"]}
    (data / "places.json").write_text(json.dumps(places), "utf-8")
    web["https://a.rs/"] = b"<p>Carbonara</p><p>900 rsd</p>"
    web["https://a.rs/2"] = b"<p>Carbonara</p><p>700 rsd</p>"

    assert _run(data, "check", "a") == 0

    items = load_menu(data, "a").items
    assert [(item.section, item.history[0].price) for item in items] == [
        ("Pice", 900),
        ("Paste", 700),
    ]


def test_the_report_tells_which_issues_to_open_and_close(
    data: Path, web: dict[str, bytes], tmp_path: Path
) -> None:
    file, report = tmp_path / "copy", tmp_path / "report.json"
    file.write_text("<p>Pasta con funghi</p><p>500 rsd</p>", "utf-8")
    _run(data, "import", "a", "2024-01-01", str(file))
    web["https://a.rs/"] = b"<p>Con funghi</p><p>600 rsd</p>"

    assert _run(data, "check", "--report", str(report)) == 1

    held = json.loads(report.read_text("utf-8"))
    assert held["close"] == []
    assert [issue["title"] for issue in held["open"]] == ["Menu held back: A", "Menu held back: B"]
    assert "    only 0 of 1 known dishes found\n" in held["open"][0]["body"]
    assert "    https://b.rs/: gone\n" in held["open"][1]["body"]

    assert _run(data, "--trust", "check", "a", "--report", str(report)) == 0

    saved = json.loads(report.read_text("utf-8"))
    assert saved["close"] == ["Menu held back: A"]
    (issue,) = saved["open"]
    assert issue["title"] == "Maybe renamed: A"
    assert '    "pasta con funghi": "con funghi"\n' in issue["body"]


def test_a_copy_without_prices_is_never_saved(data: Path, tmp_path: Path) -> None:
    file = tmp_path / "copy"
    file.write_text("<p>Zatvoreno</p>", "utf-8")

    assert _run(data, "--trust", "import", "a", "2024-01-01", str(file)) == 1


def test_running_the_program_exits_with_its_result(
    data: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file = tmp_path / "copy"
    file.write_text("<p>Gulaš</p><p>500 rsd</p>", "utf-8")
    arguments = ["skupo", "--data", str(data), "import", "a", "2024-01-01", str(file)]
    monkeypatch.setattr(sys, "argv", arguments)

    with pytest.raises(SystemExit) as end:
        runpy.run_path(str(Path(program.__file__)), run_name="__main__")

    assert end.value.code == 0


def test_a_menu_of_pictures_is_found_read_and_corrected(
    data: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _change_place(
        data,
        links=["/meni.png"],
        reader="from_picture",
        script="cyrillic",
        areas=[{"page": 1, "title": "Supe"}],
        names={"Supe": {"celeca corba": "Телећа чорба"}},
    )

    def fake_lines(pages: list[bytes], script: str, areas: tuple[Area, ...]) -> list[Line]:
        assert (pages, script, areas) == ([b"picture"], "cyrillic", (Area(page=1, title="Supe"),))
        return [Line(text="Supe", heading=True), Line(text="Целећа чорба 450")]

    monkeypatch.setattr(program, "fetch_linked", lambda *_arguments: [b"picture"])
    monkeypatch.setattr(program, "picture_lines", fake_lines)

    assert _run(data, "check", "a") == 0

    (item,) = load_menu(data, "a").items
    assert (item.id, item.name) == ("teleca corba", "Телећа чорба")


def test_a_price_that_is_not_sure_is_not_saved(
    data: Path,
    web: dict[str, bytes],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _change_place(data, reader="from_picture", script="latin")
    web["https://a.rs/"] = b"picture"
    lines = [Line(text="Supa 450"), Line(text="Riba 900", unsure=True)]
    monkeypatch.setattr(program, "picture_lines", lambda *_arguments: lines)

    assert _run(data, "check", "a") == 1

    assert "a: NOT SAVED, please look: price not read for sure: Riba 900" in capsys.readouterr().err


def test_trying_a_menu_saves_nothing(
    data: Path, web: dict[str, bytes], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    web["https://a.rs/"] = "<p>Gulaš</p><p>650 rsd</p><p>Ajvar</p><p>30 rsd</p>".encode()

    assert _run(data, "try", "a") == 0
    shown = capsys.readouterr().out
    assert "   650  Gulaš\n" in shown
    assert "same name as another dish: 1\n      30  Ajvar\n" in shown
    assert not (data / "menus" / "a.json").exists()

    file = tmp_path / "copy"
    file.write_text("<p>Zatvoreno</p>", "utf-8")
    assert _run(data, "try", "a", str(file)) == 1
    assert "it would not be saved: 1\n  no prices found\n" in capsys.readouterr().out

    assert _run(data, "try", "b") == 1
    assert "b: cannot be read: https://b.rs/: gone" in capsys.readouterr().err


def test_a_dish_that_is_too_cheap_is_not_saved(data: Path, web: dict[str, bytes]) -> None:
    web["https://a.rs/"] = "<p>Gulaš</p><p>650 rsd</p><p>Ajvar</p><p>30 rsd</p>".encode()

    assert _run(data, "check", "a") == 0

    assert [item.name for item in load_menu(data, "a").items] == ["Gulaš"]


def test_a_name_on_the_list_is_left_out_with_its_older_prices(
    data: Path,
    web: dict[str, bytes],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    page = "<p>Gulaš</p><p>650 rsd</p><p>Riblja čorba</p><p>900 rsd</p>"
    web["https://a.rs/"] = page.encode()
    assert _run(data, "check", "a") == 0
    assert len(load_menu(data, "a").items) == 2
    monkeypatch.setattr(names, "_LEFT_OUT", {names.fingerprint("RIBLJA-ČORBA")})

    assert _run(data, "check", "a") == 0

    assert [item.name for item in load_menu(data, "a").items] == ["Gulaš"]
    capsys.readouterr()
    assert _run(data, "try", "a") == 0
    assert "Lines with a price that no dish has: none" in capsys.readouterr().out

    web["https://a.rs/"] = page.replace("Riblja", "Ribla").encode()
    _change_place(data, names={"": {"ribla corba": "Riblja čorba"}})
    assert _run(data, "check", "a") == 0
    assert [item.name for item in load_menu(data, "a").items] == ["Gulaš"]


def test_a_place_without_dine_in_gets_its_pickup_prices(
    data: Path, web: dict[str, bytes], capsys: pytest.CaptureFixture[str]
) -> None:
    _change_place(data, pickup_discount=20)
    dish = "<p>Gulaš</p><p>655 rsd</p>"
    web["https://a.rs/"] = f"{dish}<p>Popust za lično preuzimanje</p><p>20 %</p>".encode()
    assert _run(data, "check", "a") == 0
    assert load_menu(data, "a").items[0].history[0].price == 524

    for other in [
        "",
        "<p>20% popusta za studente</p>",
        "<p>Lično preuzimanje</p>",
        "<p>Lično preuzimanje</p><p>120%</p>",
    ]:
        web["https://a.rs/"] = f"{dish}{other}".encode()
        assert _run(data, "check", "a") == 1
        assert "the menu does not mention 20% off for pickup" in capsys.readouterr().err


def test_a_price_that_is_too_low_does_not_take_the_name_of_another_dish(
    data: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _change_place(data, links=["/meni.png"], reader="from_picture", script="latin")
    lines = [Line(text="Teleca corba 450")]
    monkeypatch.setattr(program, "fetch_linked", lambda *_arguments: [b"picture"])
    monkeypatch.setattr(program, "picture_lines", lambda *_arguments: lines)
    assert _run(data, "check", "a") == 0

    lines[:] = [Line(text="Telcca corba 40"), Line(text="Telaca corba 450")]
    assert _run(data, "check", "a") == 0

    (item,) = load_menu(data, "a").items
    assert (item.name, item.gone, len(item.history)) == ("Teleca corba", None, 1)


def test_a_menu_with_fewer_dishes_of_one_name_is_held_back(
    data: Path, web: dict[str, bytes], capsys: pytest.CaptureFixture[str]
) -> None:
    _change_place(data, names={"": {"fokaca": ["Fokača", "Fokača sa sirom"]}})
    web["https://a.rs/"] = "<p>Fokača</p><p>260 rsd</p><p>Fokača</p><p>380 rsd</p>".encode()
    assert _run(data, "check", "a") == 0
    before = load_menu(data, "a")
    assert [item.name for item in before.items] == ["Fokača", "Fokača sa sirom"]

    web["https://a.rs/"] = "<p>Fokača</p><p>380 rsd</p>".encode()

    assert _run(data, "check", "a") == 1
    assert "fokaca: stands for 2 dishes, but the menu has 1" in capsys.readouterr().err
    assert load_menu(data, "a") == before


def test_a_menu_in_a_script_of_the_page_is_found_and_read(
    data: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    script = b'[{id:"soup",name:T("Supe"),emoji:"x"},{id:"beef",name:T("Goveda"),price:350}]END'
    _change_place(data, script_part=['{id:"soup"', "END"], reader="price_below")
    monkeypatch.setattr(program, "fetch_script", lambda *_arguments: script)

    assert _run(data, "try", "a") == 0
    assert "Supe (food)\n   350  Goveda" in capsys.readouterr().out
