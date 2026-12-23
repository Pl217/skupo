from skupo.model import Dish, Kind, Layout, Line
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

    assert read_dishes(lines, Layout("price_below", drinks_start_at=["aperitiv"])) == [
        Dish(name="Tartar biftek", price=1790, size="120 g", section="Predjela"),
        Dish(name="Merlo", price=2100, section="Predjela"),
        Dish(name="Loza", price=250, kind=Kind.DRINK, section="Aperitiv"),
    ]


def test_slash_sizes() -> None:
    lines = _lines("500", "Srpska", "610 / 910 / 1500", "Mix salata 300 g", "390")

    assert read_dishes(lines, Layout("slash_sizes")) == [
        Dish(name="Srpska mala", price=610),
        Dish(name="Srpska srednja", price=910),
        Dish(name="Srpska velika", price=1500),
        Dish(name="Mix salata", price=390, size="300 g"),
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

    assert read_dishes(lines, Layout("price_at_end", food_starts_at=["hleb"])) == [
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

    assert read_dishes(lines, Layout("after_dash", food_starts_at=["kobasice"])) == [
        Dish(name="Љута кобасица", price=420, size="310 g"),
        Dish(name="Портрир Лагер 4,6%", price=190, size="300 ml"),
        Dish(name="Портрир Лагер 4,6%", price=280, size="500 ml"),
        Dish(name="Točilica Портрир Лагер", price=16000, size="20000 ml"),
    ]


def test_only_the_listed_headings_are_sections_when_dishes_are_headings_too() -> None:
    lines = _lines("# Pizza", "# Srpska", "# 610 / 910", "# Vesuvio", "# 670", "# Pomfrit", "# 250")
    sections = {"pizza": "Pizze", "pomfrit": "Prilozi"}

    assert read_dishes(lines, Layout("slash_sizes", sections=sections)) == [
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
        (dish.name, dish.section)
        for dish in read_dishes(lines, Layout("price_at_end", sections=sections))
    ] == [("Biftek", "Po porudžbini"), ("Teletina", "Po porudžbini"), ("Ramstek", "Biftek")]


def test_price_below_with_numbered_dishes_and_the_amount_after_the_price() -> None:
    lines = _lines(
        "1. Amanet (Vranac)",
        "0.75l",
        "2. Barbara (Muskat Ham...",
        "1000,00 рсд 0,75л",
        "3. Slane palačinke",
        "500,00 rsd porcija",
    )

    assert read_dishes(lines, Layout("price_below")) == [
        Dish(name="Barbara", price=1000, size="750 ml"),
        Dish(name="Slane palačinke", price=500),
    ]


def test_one_line() -> None:
    lines = _lines(
        "# Doručak",
        "# Uz svaki doručak, kafa je 110 din.",
        "Говеђа пршута740 дин",  # noqa: RUF001 - Cyrillic on purpose
        "100г",  # noqa: RUF001 - Cyrillic on purpose
        "# Irska čorba, 510 din (sezonski)",
        "junetina 50 g, šargarepa",
        "PRASEĆE PEČENJE 1.390rsd | 100g",
        "Pečena paprika 740 din",
        "Kravlji sir, paprika \N{EN DASH} 250g",
        "Srpska Ø32cm 990 rsd",
        "Orada 2700 RSD/kg",
    )

    assert read_dishes(lines, Layout("one_line", sections={"dorucak": "Doručak"})) == [
        Dish(name="Говеђа пршута", price=740, size="100 g", section="Doručak"),
        Dish(name="Irska čorba", price=510, section="Doručak"),
        Dish(name="PRASEĆE PEČENJE", price=1390, size="100 g", section="Doručak"),
        Dish(name="Pečena paprika", price=740, size="250 g", section="Doručak"),
        Dish(name="Srpska", price=990, section="Doručak"),
        Dish(name="Orada", price=2700, size="1000 g", section="Doručak"),
    ]


def test_food_after_the_drinks_and_a_menu_repeated_further_down() -> None:
    lines = _lines(
        "# Jelovnik",
        "Omlet, 500 din",
        "# Pića",
        "Kafa, 200 din",
        "# Deserti",
        "Sufle, 580 din",
        "# Jelovnik",
        "Omlet, 400 din",
    )
    dishes = read_dishes(
        lines,
        Layout(
            "one_line", drinks_start_at=["pica"], food_starts_at=["deserti"], ends_at="jelovnik"
        ),
    )

    assert dishes == [
        Dish(name="Omlet", price=500, section="Jelovnik"),
        Dish(name="Kafa", price=200, kind=Kind.DRINK, section="Pića"),
        Dish(name="Sufle", price=580, section="Deserti"),
    ]


def test_a_heading_that_is_a_note_does_not_open_a_section() -> None:
    lines = _lines("# Doručak", "# Kafa uz doručak je 110 din.", "Omlet 430 din")

    assert read_dishes(lines, Layout("one_line")) == [
        Dish(name="Omlet", price=430, section="Doručak")
    ]


def test_last_number_with_section_titles_that_are_ordinary_lines() -> None:
    lines = _lines(
        "# Bela vina 0,75",
        "Šopska salata 250gr . 380rsd",
        "Daska sireva ... 400gr 1450",
        "paradajz, krastavac",
        "-PRILOZI-",
        "Pomfrit 200gr 270 rsd",
    )
    sections = {"bela vina": "Salate", "prilozi": "Prilozi"}

    assert read_dishes(lines, Layout("last_number", sections=sections, plain_titles=True)) == [
        Dish(name="Šopska salata", price=380, size="250 g", section="Salate"),
        Dish(name="Daska sireva", price=1450, size="400 g", section="Salate"),
        Dish(name="Pomfrit", price=270, size="200 g", section="Prilozi"),
    ]


def test_under_heading() -> None:
    lines = _lines(
        "100 din.",
        "500 gr.",
        "# Double cheese",
        "pečenica, topi sir",
        "240 din.",
        "# 2. Slatka palačinka",
        "krem, plazma",
        "( banana )",
        "270 din. keyboard_arrow_up",
        "# MINISTARSKO",
        "03,l 340,00",
        "0.5l 420.00",
        "# ORVAL",
        "033l 1.630,00",
    )

    assert read_dishes(lines, Layout("under_heading", sections={})) == [
        Dish(name="Double cheese", price=240, size="500 g"),
        Dish(name="Slatka palačinka: krem, plazma (banana)", price=270),
        Dish(name="MINISTARSKO", price=340, size="300 ml"),
        Dish(name="MINISTARSKO", price=420, size="500 ml"),
        Dish(name="ORVAL", price=1630, size="330 ml"),
    ]


def test_letter_sizes() -> None:
    lines = _lines(
        "Dostava+150 dinPreuzimanje",
        "# Amigos",
        "M26×14 cm670dinL42×18 cm1410dinXL50×22 cm1790dinDodaj",  # noqa: RUF001 - as on the site
        "# XO Morning",
        "M - 2 jaja420dinL - 3 jaja440dinDodaj",
        "# Sombrero",
        "kulen, pavlaka 300g",
        "410dinDodaj",
        "# Focaccia",
        "maslinovo ulje",
        "210dinDodaj",
        "# Napici",
        "Voda Rosa 0.5140dinDodaj",
        "Heineken 0.33",
        "i250dinDodaj",
    )

    assert read_dishes(lines, Layout("letter_sizes", sections={})) == [
        Dish(name="Amigos M", price=670),
        Dish(name="Amigos L", price=1410),
        Dish(name="Amigos XL", price=1790),
        Dish(name="XO Morning M", price=420),
        Dish(name="XO Morning L", price=440),
        Dish(name="Sombrero", price=410, size="300 g"),
        Dish(name="Focaccia", price=210),
        Dish(name="Voda Rosa", price=140, size="500 ml"),
        Dish(name="Heineken", price=250, size="330 ml"),
    ]


def test_letter_sizes_in_the_older_layout() -> None:
    lines = _lines("# Amigos,,,,,490/ 1050/ 1390", "# Tunna,,,, 640", "# El Tonno,,,330rsd")

    assert read_dishes(lines, Layout("letter_sizes", sections={})) == [
        Dish(name="Amigos M", price=490),
        Dish(name="Amigos L", price=1050),
        Dish(name="Amigos XL", price=1390),
        Dish(name="Tunna", price=640),
        Dish(name="El Tonno", price=330),
    ]
