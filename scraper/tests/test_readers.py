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

    assert read_dishes(lines, "price_below", drinks="aperitiv") == [
        Dish(name="Tartar biftek", price=1790, size="120 g"),
        Dish(name="Merlo", price=2100),
        Dish(name="Loza", price=250, kind=Kind.DRINK),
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

    assert read_dishes(lines, "price_at_end", food="hleb") == [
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

    assert read_dishes(lines, "after_dash", food="kobasice") == [
        Dish(name="Љута кобасица", price=420, size="310 g"),
        Dish(name="Портрир Лагер 4,6%", price=190, size="300 ml"),
        Dish(name="Портрир Лагер 4,6%", price=280, size="500 ml"),
        Dish(name="Točilica Портрир Лагер", price=16000, size="20000 ml"),
    ]
