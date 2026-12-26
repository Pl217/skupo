from dataclasses import replace

from skupo.model import Dish, Kind, Layout, Line, Mistake
from skupo.store import Place
from skupo.trial import Look, describe, merged, skipped, unread, unused

_ONE_LINE = Layout("one_line")
_PLACE = Place(slug="a", name="A", address="Ulica 1", url="https://a.rs", layout=_ONE_LINE)
_LOOK = Look(lines=[], read=[], named=[], found={}, wrong=[], edited=None)


def _lines(*texts: str) -> list[Line]:
    return [Line(text=text.removeprefix("# "), heading=text.startswith("# ")) for text in texts]


def test_a_price_without_a_dish_is_found_among_equal_ones() -> None:
    lines = _lines(
        "Musaka 650 din",
        "Od 15 do 19: 550 din",
        "Supa 550 din",
        "Od 15 do 19: 450 din",
        "Riba 200g 30 din",
        "Otvoreno od 2015",
    )
    dishes = [
        Dish(name="Hleb", price=70),
        Dish(name="Musaka", price=650),
        Dish(name="Supa", price=550),
    ]

    assert unread(lines, dishes, _PLACE) == ["Od 15 do 19: 550 din", "Od 15 do 19: 450 din"]


def test_without_currencies_every_number_can_be_a_price() -> None:
    lines = _lines(
        "450",
        "Supa",
        "200",
        "Riba . . . . . . 1.900,00",
        "Uz ovo jelo, koje pravimo po receptu iz 1950, preporučujemo čašu domaćeg vina i svež hleb"
        " iz naše pekare",
        "Musaka",
        "650",
        "Musaka",
        "650",
    )

    assert unread(lines, [Dish(name="Supa", price=200)], _PLACE) == [
        "450",
        "Riba 1.900,00",
        "Musaka | 650",
    ]


def test_a_price_glued_to_another_number_is_no_missed_one() -> None:
    lines = _lines("Hleb 6 400 rsd", "Porodična 46710 rsd", "Tuna 1 080 rsd", "Riba 6 300 rsd")
    dishes = [
        Dish(name="Hleb 6", price=400),
        Dish(name="Porodična", price=710),
        Dish(name="Tuna", price=1080),
    ]

    assert unread(lines, dishes, _PLACE) == ["Riba 6 300 rsd"]


def test_a_price_that_its_line_repeats_is_no_missed_one() -> None:
    lines = _lines("280 din - 380 dinRaspon cena: od 280 din do 380 din")
    dishes = [Dish(name="Supa", price=280), Dish(name="Supa", price=380)]

    assert unread(lines, dishes, _PLACE) == []
    assert unread(lines, dishes[:1], _PLACE) == [line.text for line in lines]


def test_a_missed_price_in_a_paragraph_is_shown_with_its_start() -> None:
    text = "Riba " + "sa blitvom " * 12
    lines = _lines(f"{text}1.250 din", f"{text}od 1950")

    assert unread(lines, [], _PLACE) == [f"{text[:100]} … 1.250 din"]


def test_only_the_last_number_of_a_row_in_a_picture_can_be_a_price() -> None:
    lines = _lines("Pihtije", "Sir 200 380", "Masline 100 250")

    place = replace(_PLACE, layout=Layout("from_picture"), script="latin")

    assert unread(lines, [Dish(name="Sir", price=380)], place) == ["Masline 100 250"]


def test_what_follows_the_menu_is_not_searched() -> None:
    lines = _lines("# Jelovnik", "Supa, 200 din", "# Stari jelovnik", "Supa, 150 din")
    place = replace(_PLACE, layout=Layout("one_line", ends_at="stari jelovnik"))

    assert unread(lines, [Dish(name="Supa", price=200)], place) == []


def test_skipped_dishes() -> None:
    supa, supa_again = Dish(name="Supa", price=200), Dish(name="SUPA", price=200)
    ajvar = Dish(name="Ajvar", price=30)
    tonno = [Dish(name="Tonno", price=900), Dish(name="Tonno", price=700)]
    named = [supa, supa_again, *tonno]
    look = replace(_LOOK, read=[ajvar, *named], named=named, found={"supa": supa})

    assert skipped(_PLACE, look) == [ajvar, *tonno]
    cheap = replace(look, named=[ajvar, *named], found={"supa": supa, "ajvar": ajvar})
    assert skipped(replace(_PLACE, lowest_price=30), cheap) == tonno


def test_dishes_that_several_sections_have() -> None:
    first = Dish(name="Dunja", price=360, size="30 ml", section="Sokolova")
    again = replace(first, name="DUNJA", section="Baraba")
    others = [replace(first, name="Loza"), replace(again, price=310), replace(again, size="50 ml")]

    assert merged(replace(_LOOK, named=[first, first, *others, again])) == [again]


def test_settings_that_do_nothing() -> None:
    lines = _lines("# Pića", "Kafa, 150 din", "# Pljeskavice", "Mala, 300 din")
    layout = Layout(
        "one_line",
        drinks_start_at=["pica", "vina"],
        food_starts_at=["pljeskavice", "hrana"],
        ends_at="kontakt",
        sections={"pljeskavice": "Pljeskavice", "supe": "Supe"},
        mistakes={"Pljeskavice": Mistake.PORTIONS, "Pića": Mistake.PRICES, "Riba": Mistake.PRICES},
    )
    names = {
        "Pljeskavice": {
            "mala": "Mala pljeskavica",
            "velka": "Velika pljeskavica",
            "posna": ("Posna", "Posna mala"),
            "ljuta": ("Ljuta", "Ljuta mala"),
        }
    }
    read = [
        Dish(name="Kafa", price=150, kind=Kind.DRINK),
        Dish(name="Mala", price=300, section="Pljeskavice"),
        Dish(name="Ljuta", price=400, section="Pljeskavice"),
        Dish(name="Ljuta", price=5, section="Pljeskavice"),
    ]

    assert unused(
        replace(_PLACE, layout=layout, names=names, dated=True),
        replace(_LOOK, lines=lines, read=read),
    ) == [
        'drinks_start_at: "vina"',
        'food_starts_at: "hrana"',
        'ends_at: "kontakt"',
        'sections: "supe"',
        'mistakes: "Riba"',
        'names: "velka" in "Pljeskavice"',
        'names: "posna" in "Pljeskavice"',
        'names: "ljuta" in "Pljeskavice" stands for 2 dishes, but the menu has 1',
        "dated: the menu does not say when it was edited",
    ]
    dated = replace(_PLACE, dated=True)
    assert unused(dated, replace(_LOOK, lines=lines, read=read, edited="2026-01-01")) == []


def test_in_a_picture_a_name_also_corrects_what_is_nearly_the_same() -> None:
    read = [Dish(name="Telcca čorba", price=450, section="Supe")]
    named = [Dish(name="Teleća čorba", price=450, section="Supe")]
    names = {"Supe": {"telcea corba": "Teleća čorba", "ribja corba": "Riblja čorba"}}
    place = replace(_PLACE, layout=Layout("from_picture"), script="latin", names=names)

    assert unused(place, replace(_LOOK, lines=_lines("# Supe"), read=read, named=named)) == [
        'names: "ribja corba" in "Supe"'
    ]


def test_the_description_ends_with_what_needs_a_look() -> None:
    supa = Dish(name="Supa", price=200, size="300 ml", section="Supe")
    corba = Dish(name="Čorba", price=1200, section="Supe")
    kafa = Dish(name="Kafa", price=150, kind=Kind.DRINK)
    look = replace(
        _LOOK,
        lines=_lines(
            "# Supe", "Supa, 200 din", "Čorba, 1.200 din", "Kafa, 150 din", "Čaj: 120 din"
        ),
        read=[supa, corba, kafa],
        named=[supa, corba, kafa],
        found={"supa": supa, "corba": corba, "kafa": kafa},
        wrong=["only 2 of 9 known dishes found"],
    )

    assert (
        "\n".join(describe(_PLACE, look))
        == """
Supe (food)
   200  Supa, 300 ml
  1200  Čorba

No section (drink)
   150  Kafa

Lines with a price that no dish has: 1
  Čaj: 120 din

Left out: too cheap to be true, or the same name as another dish: none

Saved once, although several sections have it: none

Settings that do nothing here (older copies may need them): none

Looks wrong, so it would not be saved: 1
  only 2 of 9 known dishes found

A: 3 dishes and drinks. Nothing was saved."""
    )


def test_lowered_prices_are_explained() -> None:
    text = "\n".join(describe(replace(_PLACE, pickup_discount=20), _LOOK))

    assert "The prices above are 20% lower than on the menu, for pickup." in text
