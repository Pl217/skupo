from skupo.model import Dish, Kind, Line
from skupo.readers import read_dishes


def _lines(*texts: str) -> list[Line]:
    # A text that starts with "# " is a heading.
    return [Line(text=text.removeprefix("# "), heading=text.startswith("# ")) for text in texts]


def test_price_below() -> None:
    lines = _lines(
        "# Predjela",
        "990 rsd",
        "Tartar biftek",
        "biftek, senf, 120 g",
        "1.790,00 RSD",
        "Ovo vino " + "je izuzetno " * 10,
        "Merlo - alk. 14% vol",
        "2.100 din.",
        "Opis bez jela",
        "# Aperitiv",
        "Loza",
        "250 rsd",
    )

    assert read_dishes(lines, "price_below", drinks_start_at="aperitiv") == [
        Dish(name="Tartar biftek", price=1790, size="120 g", section="Predjela"),
        Dish(name="Merlo", price=2100, section="Predjela"),
        Dish(name="Loza", price=250, kind=Kind.DRINK, section="Aperitiv"),
    ]


def test_slash_sizes() -> None:
    lines = _lines("500", "Srpska", "610 / 910 / 1500", "Mix salata", "390")

    assert read_dishes(lines, "slash_sizes") == [
        Dish(name="Srpska mala", price=610),
        Dish(name="Srpska srednja", price=910),
        Dish(name="Srpska velika", price=1500),
        Dish(name="Mix salata", price=390),
    ]


def test_price_at_end_with_drinks_first() -> None:
    lines = _lines(
        "Dunja 0,03 l ........ 240,00",
        "Hleb",
        "Pohovana paprika sa sirom 200 g",
        "/ Fried peppers/ 1.620,00",
        "Slatko 5,00",
        "Kajmak 40,00",
    )

    assert read_dishes(lines, "price_at_end", food_starts_at="hleb") == [
        Dish(name="Dunja", price=240, size="30 ml", kind=Kind.DRINK),
        Dish(name="Pohovana paprika sa sirom", price=1620),
    ]


def test_after_dash() -> None:
    lines = _lines(
        "Кобасице",
        "Љута кобасица 310 г - 420 дин.",  # noqa: RUF001 - Cyrillic on purpose
        "ПРОМО пиво - 200 дин.",
        "Портрир - 190 дин. / 280 дин.",
        "Лагер / 4,6% / 45 ИБУ",
        "Портрир / Лагер / 4,6% - 16.000 дин.",
    )

    assert read_dishes(lines, "after_dash", food_starts_at="kobasice") == [
        Dish(name="Љута кобасица", price=420, size="310 g"),
        Dish(name="Портрир Лагер 4,6%", price=190, size="300 ml"),
        Dish(name="Портрир Лагер 4,6%", price=280, size="500 ml"),
        Dish(name="Točilica Портрир Лагер", price=16000, size="20000 ml"),
    ]


def test_only_the_listed_headings_are_sections_when_dishes_are_headings_too() -> None:
    lines = _lines("# Pizza", "# Srpska", "# 610 / 910", "# Vesuvio", "# 670", "# Pomfrit", "# 250")
    sections = {"pizza": "Pizze", "pomfrit": "Prilozi"}

    assert read_dishes(lines, "slash_sizes", sections=sections) == [
        Dish(name="Srpska mala", price=610, section="Pizze"),
        Dish(name="Srpska srednja", price=910, section="Pizze"),
        Dish(name="Vesuvio", price=670, section="Pizze"),
        Dish(name="Pomfrit", price=250, section="Prilozi"),
    ]


def test_a_dish_named_like_a_section_does_not_open_it() -> None:
    lines = _lines(
        "PO PORUDŽBINI",
        "Biftek 250 g ..... 1.900,00",
        "Teletina ..... 1.500,00",
        "BIFTEK / STEAK",
        "Ramstek ..... 2.100,00",
    )
    sections = {"po porudzbini": "Po porudžbini", "biftek": "Biftek"}

    assert [
        (dish.name, dish.section) for dish in read_dishes(lines, "price_at_end", sections=sections)
    ] == [("Biftek", "Po porudžbini"), ("Teletina", "Po porudžbini"), ("Ramstek", "Biftek")]
