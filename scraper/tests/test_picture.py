import stat
import subprocess
import time
from itertools import starmap
from typing import TYPE_CHECKING

import pytest

from skupo import picture as module
from skupo.model import Area, Line
from skupo.picture import picture_lines

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

_WHOLE = [Area(page=1)]


# Letters as lines on a grid of 4 x 6: the container has no fonts to draw a menu with.
_SHAPES = {
    "A": ["0,0 2,6 4,0", "0.7,2 3.3,2"],
    "K": ["0,0 0,6", "4,6 0,2.4", "1.4,3.7 4,0"],
    "P": ["0,0 0,6 3,6 4,5 4,4 3,3 0,3"],
    "S": ["4,5.2 3,6 1,6 0,5 0,4 1,3.2 3,2.8 4,2 4,1 3,0 1,0 0,0.8"],
    "U": ["0,6 0,1 1,0 3,0 4,1 4,6"],
    "0": ["1,0 0,1.5 0,4.5 1,6 3,6 4,4.5 4,1.5 3,0 1,0"],
    "4": ["3,0 3,6 0,2 4,2"],
    "5": ["3.8,6 0.6,6 0.3,3.4 1.2,3.9 3,3.9 4,2.8 4,1 3,0 1,0 0,0.8"],
}


def _drawn(left: int, bottom: int, text: str) -> str:
    commands: list[str] = []
    for place, letter in enumerate(text):
        for line in _SHAPES.get(letter, ()):
            points = [point.split(",") for point in line.split()]
            spots = [
                f"{left + 2 * float(x) + 12 * place:.1f} {bottom + 2 * float(y):.1f}"
                for x, y in points
            ]
            commands.append(f"{' l '.join(spots).replace(' l ', ' m ', 1)} l S")
    return " ".join(commands)


def _pdf(*rows: tuple[int, int, str]) -> bytes:
    """Make a page of 400 x 600 points; each row says how far from the left and the bottom.

    Returns:
        The PDF, which Poppler reads although it has no table of contents.
    """
    content = f"1.6 w 1 J 1 j {' '.join(starmap(_drawn, rows))}"
    return (
        "%PDF-1.4\n"
        "1 0 obj <</Type /Catalog /Pages 2 0 R>> endobj\n"
        "2 0 obj <</Type /Pages /Kids [3 0 R] /Count 1>> endobj\n"
        "3 0 obj <</Type /Page /Parent 2 0 R /MediaBox [0 0 400 600] /Contents 4 0 R>> endobj\n"
        f"4 0 obj <</Length {len(content)}>> stream\n{content}\nendstream endobj\n"
        "trailer <</Root 1 0 R>>\n%%EOF"
    ).encode("ascii")


_MENU = _pdf((40, 500, "SUPA"), (300, 500, "450"), (40, 400, "KUPUS"), (300, 400, "450"))


def test_the_lines_of_a_picture_are_read() -> None:
    picture = subprocess.run(
        ("/usr/bin/pdftoppm", "-png", "-singlefile", "-r", "200", "-"),
        input=_MENU,
        capture_output=True,
        check=True,
    ).stdout

    assert picture_lines([picture], "latin", _WHOLE) == [
        Line(text="SUPA 450"),
        Line(text="KUPUS 450"),
    ]


def test_each_area_is_read_below_its_title() -> None:
    soup = Area(page=1, box=(0, 10, 100, 25), title="Supe")
    stew = Area(page=2, box=(0, 25, 100, 50), title="Kuvana jela")

    assert picture_lines([_MENU, _MENU], "latin", [stew, soup]) == [
        Line(text="Kuvana jela", heading=True),
        Line(text="KUPUS 450"),
        Line(text="Supe", heading=True),
        Line(text="SUPA 450"),
    ]


type _Rows = list[tuple[float, str]]


def _read(
    monkeypatch: pytest.MonkeyPatch,
    *readings: _Rows,
    sizes: bool = True,
    one_dish: bool = False,
    dotted: bool = False,
    odd_prices: bool = False,
    large: bool = False,
) -> list[Line]:
    """Let Tesseract read these rows, a list per reading, each with its place from the top.

    Returns:
        What becomes of them.
    """
    left = [
        [module._Row(y=y, text=text, sure=90 - place, odd=odd_prices) for y, text in rows]
        for place, rows in enumerate(readings)
    ]
    monkeypatch.setattr(module, "_READINGS", module._READINGS[: len(left)])
    monkeypatch.setattr(module, "_AT_ONCE", 1)
    monkeypatch.setattr(module, "_read", lambda *_arguments: left.pop(0))
    area = Area(
        page=1,
        sizes=sizes,
        one_dish=one_dish,
        dotted=dotted,
        odd_prices=odd_prices,
        large=large,
    )
    return picture_lines([_MENU], "latin", [area])


def test_the_price_most_readings_have_is_taken(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _read(
        monkeypatch, [(0.1, "Gulaš 300")], [(0.101, "Gulaš 900")], [(0.102, "Gulas 900 din")]
    ) == [Line(text="Gulaš 900")]


def test_a_price_can_end_in_another_digit_than_0(monkeypatch: pytest.MonkeyPatch) -> None:
    rows: _Rows = [(0.1, "Rižoto 619"), (0.2, "Pica . . 989"), (0.3, "Vege"), (0.31, "49")]
    dish: _Rows = [(0.1, "SUPER KOMBO"), (0.13, "Parče + piće 369")]

    assert _read(monkeypatch, rows, rows, dotted=True, odd_prices=True) == [
        Line(text="Rižoto 619", odd_price=True),
        Line(text="Pica . . 989", odd_price=True),
        Line(text="Vege 49", odd_price=True),
    ]
    assert _read(monkeypatch, dish, dish, one_dish=True, odd_prices=True) == [
        Line(text="SUPER KOMBO Parče + piće 369", odd_price=True)
    ]


def test_a_price_without_a_majority_is_not_sure(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _read(monkeypatch, [(0.1, "Gulaš 300")], [(0.1, "Gulaš 900")]) == [
        Line(text="Gulaš 300", unsure=True)
    ]


def test_a_row_only_one_reading_has_is_a_stain(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _read(monkeypatch, [(0.1, "Gulaš 900"), (0.2, "_- 10")], [(0.1, "Gulaš 900")]) == [
        Line(text="Gulaš 900")
    ]


def test_a_portion_that_is_not_read_the_same_is_left_out(monkeypatch: pytest.MonkeyPatch) -> None:
    rows: list[_Rows] = [[(0.1, f"Gulaš {size} g 900")] for size in (300, 800, 300)]

    assert _read(monkeypatch, *rows) == [Line(text="Gulaš   900")]
    rows[1] = rows[0]
    assert _read(monkeypatch, *rows) == [Line(text="Gulaš 300 g 900")]
    assert _read(monkeypatch, *rows, sizes=False) == [Line(text="Gulaš   900")]


def test_a_price_half_a_row_lower_belongs_to_the_dish(monkeypatch: pytest.MonkeyPatch) -> None:
    rows: _Rows = [(0.1, "Gulaš"), (0.11, "900 RSD"), (0.2, "Supa"), (0.22, "400"), (0.23, "x")]

    assert _read(monkeypatch, rows, rows) == [
        Line(text="Gulaš 900 RSD"),
        Line(text="Supa"),
        Line(text="400"),
        Line(text="x"),
    ]


def test_large_print_may_be_less_even(monkeypatch: pytest.MonkeyPatch) -> None:
    rows: list[_Rows] = [[(0.1, "Šlag 70")], [(0.107, "Šlag 70")]]

    assert _read(monkeypatch, *rows) == []
    assert _read(monkeypatch, *rows, large=True) == [Line(text="Šlag 70")]


@pytest.mark.parametrize(
    ("pictures", "height"),
    [
        ([(500, 72)], 1650),  # as high as the page of 600 points
        ([(200, 72)], 3000),  # only a drawing
        ([(500, 72), (900, 600)], 1650),  # the drawing is finer, but still small
        ([(500, 0)], 1650),  # of an unknown size
        ([], 3000),
    ],
)
def test_a_page_is_shown_as_large_as_its_main_picture_allows(
    monkeypatch: pytest.MonkeyPatch, pictures: list[tuple[int, int]], height: float
) -> None:
    table = "\n".join(
        f"   1     {at} image     400   {pixels}  rgb  3  8  jpeg  no  9  0  {inch}  {inch} 9K 5%"
        for at, (pixels, inch) in enumerate(pictures)
    )
    monkeypatch.setattr(
        module,
        "_run",
        lambda command, _given: (
            table.encode() if "-list" in command else b"Page    1 size:      400 x 600 pts"
        ),
    )

    assert [page.best_height for page in module._pages([_MENU])] == [pytest.approx(height)]


def test_a_very_long_page_counts_as_several(monkeypatch: pytest.MonkeyPatch) -> None:
    size = b"Page    1 size:      200 x 1001 pts"
    table = b"   1     0 image     200   1001  rgb  3  8  jpeg   no   9  0  72  72 9K 5%"
    monkeypatch.setattr(
        module, "_run", lambda command, _given: table if "-list" in command else size
    )

    pages = list(module._pages([_MENU]))

    assert [(page.number, page.height, page.top, page.goes_on) for page in pages] == [
        (1, 300, 0, True),
        (1, 300, 300, True),
        (1, 300, 600, True),
        (1, 300, 900, False),
    ]
    assert pages[0].best_height == pytest.approx(990)  # 3.3 times the 300 pixels in a part
    shown: list[str] = []

    def run(command: Sequence[str], _given: bytes) -> bytes:
        shown.extend(command[command.index("-y") + 1 :][:1] if "-y" in command else ())
        return b""

    monkeypatch.setattr(module, "_run", run)
    area = Area(page=3, box=(0, 10, 100, 110))
    assert module._read(pages[2], area, (1.0, "11"), "hrv") == []
    assert shown == ["2079"]  # two parts of 990, and a tenth of the third


def test_an_area_cannot_go_past_the_end_of_a_normal_page() -> None:
    with pytest.raises(ValueError, match="past the end of page 1"):
        picture_lines([_MENU], "latin", [Area(page=1, box=(0, 10, 100, 110))])


def test_large_print_is_shown_smaller(monkeypatch: pytest.MonkeyPatch) -> None:
    page = module._Page(pdf=_MENU, number=1, width=400, height=600, best_height=3000)
    shown: list[str] = []

    def run(command: Sequence[str], _given: bytes) -> bytes:
        shown.extend(command[command.index("-r") + 1 :][:1] if "-r" in command else ())
        return b""

    monkeypatch.setattr(module, "_run", run)
    for large in (False, True):
        assert module._read(page, Area(page=1, large=large), (1.0, "11"), "hrv") == []

    assert shown == ["360.000", "216.000"]


def test_the_rows_of_one_dish_are_joined(monkeypatch: pytest.MonkeyPatch) -> None:
    rows: _Rows = [(0.1, "ćuretina na 1660 RSD"), (0.12, "azijski način 1040 RSD"), (0.13, "300g")]

    assert _read(monkeypatch, rows, rows, one_dish=True, sizes=False) == [
        Line(text="1660"),
        Line(text="ćuretina na azijski način 1040"),
    ]
    assert _read(monkeypatch, rows[2:], rows[2:], one_dish=True) == []


def test_words_that_only_one_reading_sees_in_a_row_of_dots_are_dropped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rows: list[_Rows] = [
        [(0.1, "Gula ooo eec 900,00rsd"), (0.2, "Sarme 620")],
        [(0.1, "Gulaš nnego .. 900,00"), (0.2, "Sarma 620")],
        [(0.1, "Gulaš .... 900,00"), (0.2, "Garme 620")],
    ]

    assert _read(monkeypatch, *rows, dotted=True) == [
        Line(text="Gulaš .... 900,00"),
        Line(text="Sarme 620"),
    ]
    rows = [[(0.1, "Gulaš čorba 900,00rsd")], [(0.1, "Gulaš čorba")]]
    assert _read(monkeypatch, *rows, rows[0][:], dotted=True)[0].text == "Gulaš čorba 900,00rsd"


def test_an_area_can_be_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _read(monkeypatch, [], []) == []


@pytest.mark.parametrize(
    ("read", "meant"),
    [
        ("Урнебес З00гр 5ОО", "Урнебес 300 гр 500"),  # noqa: RUF001
        ("Ајвар 100тр", "Ајвар 100 гр"),  # noqa: RUF001
        ("Sok 0.25L 210", "Sok 0,25l 210"),
        ("Зимница 100 ЗОЗ", "Зимница 100 ЗОЗ"),  # noqa: RUF001
        ("Вода о,ЗЗл 70", "Вода 0,33l 70"),  # noqa: RUF001
        ("Сир д00гр 550", "Сир 400 гр 550"),  # noqa: RUF001
        ("Gulaš SOOB 720", "Gulaš 500g 720"),
        ("Pita 40og 700", "Pita 400g 700"),
        ("Batak Ikg 1.400", "Batak 1kg 1.400"),
        ("Vinjak S5YO 280,00", "Vinjak 5YO 280,00"),
        ("Šljiva 12Y0 $20,00", "Šljiva 12YO 520,00"),
    ],
)
def test_digits_read_as_letters_are_corrected(read: str, meant: str) -> None:
    assert module._spelled(read) == meant


def test_a_program_that_hangs_is_stopped(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    program = tmp_path / "sleeps"
    program.write_text("#!/bin/sh\nexec sleep 30\n", "utf-8")
    program.chmod(stat.S_IRWXU)
    monkeypatch.setattr(module, "_TIMEOUT", 0.1)

    with pytest.raises(subprocess.TimeoutExpired):
        module._run([str(program)], b"")


def test_a_price_that_some_readings_miss_is_still_doubted(monkeypatch: pytest.MonkeyPatch) -> None:
    rows: list[_Rows] = [[(0.1, text)] for text in ("Gulaš", "Gulaš 300", "Gulaš 900")]

    assert _read(monkeypatch, *rows, rows[0]) == [Line(text="Gulaš")]
    assert _read(monkeypatch, *rows) == [Line(text="Gulaš 300", unsure=True)]
    assert _read(monkeypatch, *rows[:2], rows[0]) == [Line(text="Gulaš")]


def test_a_price_that_is_not_rounded_is_not_sure(monkeypatch: pytest.MonkeyPatch) -> None:
    rows: _Rows = [(0.1, "Espreso 195"), (0.2, "Vinjak 12"), (0.3, "Sok 0,75"), (0.31, "300")]

    assert _read(monkeypatch, rows, rows) == [
        Line(text="Espreso 195", unsure=True),
        Line(text="Vinjak 12"),
        Line(text="Sok   300"),
    ]
    assert _read(monkeypatch, rows[:1], rows[:1], one_dish=True) == [
        Line(text="Espreso 195", unsure=True)
    ]


def test_an_error_stops_the_other_readings(monkeypatch: pytest.MonkeyPatch) -> None:
    started: list[int] = []

    def hangs(*_arguments: object) -> list[module._Row]:
        started.append(1)
        time.sleep(0.05)
        raise subprocess.TimeoutExpired("tesseract", 1)

    monkeypatch.setattr(module, "_AT_ONCE", 1)
    monkeypatch.setattr(module, "_read", hangs)

    with pytest.raises(subprocess.TimeoutExpired):
        picture_lines([_MENU], "latin", _WHOLE * 10)
    assert len(started) < 5
