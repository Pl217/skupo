import pytest

from skupo.model import Dish, Kind, Layout, Line, Mistake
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
        "Prebranac 450g 390.00",
        "Dimljena butkica                400 g     1.600,00 RSD",
        "Norma                           komad       720,00 RSD",
    )

    assert read_dishes(lines, Layout("price_at_end", food_starts_at=["hleb"])) == [
        Dish(name="Dunja", price=240, size="30 ml", kind=Kind.DRINK),
        Dish(name="Pohovana paprika sa sirom", price=1620),
        Dish(name="Kajmak", price=40),
        Dish(name="Prebranac", price=390, size="450 g"),
        Dish(name="Dimljena butkica", price=1600, size="400 g"),
        Dish(name="Norma", price=720),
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
        "Daska......500g /250g  2200/1100 din",
    )

    assert read_dishes(lines, Layout("one_line", sections={"dorucak": "Doručak"})) == [
        Dish(name="Говеђа пршута", price=740, size="100 g", section="Doručak"),
        Dish(name="Irska čorba", price=510, section="Doručak"),
        Dish(name="PRASEĆE PEČENJE", price=1390, size="100 g", section="Doručak"),
        Dish(name="Pečena paprika", price=740, size="250 g", section="Doručak"),
        Dish(name="Srpska", price=990, section="Doručak"),
        Dish(name="Orada", price=2700, size="1000 g", section="Doručak"),
        Dish(name="Daska", price=2200, size="500 g", section="Doručak"),
        Dish(name="Daska", price=1100, size="250 g", section="Doručak"),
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


def test_price_below_with_a_price_per_kilogram_glued_to_the_name() -> None:
    lines = _lines("Лигње на жарукг", "5600 рсд", "Ражањ 1 кг", "2000 рсд")

    assert read_dishes(lines, Layout("price_below")) == [
        Dish(name="Лигње на жару (кг)", price=5600),
        Dish(name="Ражањ", price=2000, size="1000 g"),
    ]


def test_price_below_with_ages_and_notes() -> None:
    lines = _lines(
        "Uz suve poslastice konzumiraju se vina starijeg godišta.",
        "Bela vina se piju uz ribu i laganu hranu.",
        "Sovinjon blan „Zvonko Bogdan“ iz podruma Bača - alk. 13,5% vol.",
        "0.75l",
        "2190 rsd",
        "Čivas 12 g.",
        "0,03l",
        "520 rsd",
        "Rakija - 18g",
        "0,03l",
        "550 rsd",
        "Med 15 g",
        "60 rsd",
    )

    assert read_dishes(lines, Layout("price_below")) == [
        Dish(name="Sovinjon blan „Zvonko Bogdan“ iz podruma Bača", price=2190, size="750 ml"),
        Dish(name="Čivas 12 godina", price=520, size="30 ml"),
        Dish(name="Rakija 18 godina", price=550, size="30 ml"),
        Dish(name="Med", price=60, size="15 g"),
    ]


def test_letter_sizes_with_the_prices_above_the_name() -> None:
    lines = _lines("# Menu", "# M-420, L-850, XL-1150", "# Amigos", "pelat, sir", "# Kraj")

    assert read_dishes(lines, Layout("letter_sizes", sections={})) == [
        Dish(name="Amigos M", price=420),
        Dish(name="Amigos L", price=850),
        Dish(name="Amigos XL", price=1150),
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


def test_price_between_the_dish_and_its_weight() -> None:
    lines = _lines(
        "Pršuta",
        "1.480",
        "250g",
        "Paleta sireva",
        "1.980",
        "(Gorgonzola, feta) 400g",
        "Ćevapi 300 g",
        "810,00",
        "# Ražnjići 500 g",
        "950,00",
        "sa 2 priloga",
        "# Čorba",
        "380",
    )

    assert read_dishes(lines, Layout("price_between", sections={})) == [
        Dish(name="Pršuta", price=1480, size="250 g"),
        Dish(name="Paleta sireva", price=1980, size="400 g"),
        Dish(name="Ćevapi", price=810, size="300 g"),
        Dish(name="Ražnjići", price=950, size="500 g"),
        Dish(name="Čorba", price=380),
    ]


def test_name_then_price() -> None:
    lines = _lines(
        "2026",
        "# Glavni tanjiri",
        "Karađorđeva",
        "Sa kajmakom",
        "1.190",
        "300",
        "Pršuta 50 g",
        "510",
        "# Rakija",
        "Dobra šljiva",
        "ranka · 0.03 / 0.7",
        "290/ 6.500",
    )

    assert read_dishes(lines, Layout("name_then_price", drinks_start_at=["rakija"])) == [
        Dish(name="Karađorđeva", price=1190, section="Glavni tanjiri"),
        Dish(name="Pršuta", price=510, size="50 g", section="Glavni tanjiri"),
        Dish(name="Dobra šljiva", price=290, size="30 ml", kind=Kind.DRINK, section="Rakija"),
        Dish(name="Dobra šljiva", price=6500, size="700 ml", kind=Kind.DRINK, section="Rakija"),
    ]


def test_with_code() -> None:
    lines = _lines(
        "Meni",
        "# 114 Supa sa nudlama i 800 RSD povrćem",
        "# 305 Kineski hleb 6 400 RSD",
        "803 Pržene nudle sa junetinom, 570RSD",
        "# povrćem",
        "C1 Krastavac 80 RSD",
        "1 Coca Cola 0,25 200 RSD",
    )

    assert read_dishes(lines, Layout("with_code", sections={})) == [
        Dish(name="Supa sa nudlama i povrćem", price=800),
        Dish(name="Kineski hleb 6", price=400),
        Dish(name="Pržene nudle sa junetinom, povrćem", price=570),
        Dish(name="Krastavac", price=80),
        Dish(name="Coca Cola", price=200, size="250 ml"),
    ]


def test_weight_then_price() -> None:
    lines = _lines(
        "Sirevi                    250g",
        "dimljeni i gauda      1500 rsd",
        "Daska/ Mini daska      560 / 300g",
        "3100 rsd",
        "pršuta i masline     / 2150 rsd",
        "/ 90 rsd",
        "kulen, gauda",
        "500g",
        "Smash Burger          1300 rsd",
        "Pomfrit       200g    250 rsd",
        "Lasagne",
        "juneće meso   500g    950 rsd",
    )

    assert read_dishes(lines, Layout("weight_then_price")) == [
        Dish(name="Sirevi", price=1500, size="250 g"),
        Dish(name="Daska", price=3100, size="560 g"),
        Dish(name="Mini daska", price=2150, size="300 g"),
        Dish(name="Smash Burger", price=1300, size="500 g"),
        Dish(name="Pomfrit", price=250, size="200 g"),
        Dish(name="Lasagne", price=950, size="500 g"),
    ]


def test_under_heading_with_the_weight_in_the_name() -> None:
    lines = _lines("# Bistecca (1kg)", "8.500 rsd")

    assert read_dishes(lines, Layout("under_heading", sections={})) == [
        Dish(name="Bistecca", price=8500, size="1000 g")
    ]


def test_price_above() -> None:
    lines = _lines(
        "# Predjela",
        "4.800 RSD",
        "# Plata",
        "za 2",
        "Izbor sireva",
        "580 RSD",
        "# Urnebes",
        "# Prilozi",
        "440 RSD",
        "# Pomfrit",
        "2000 rsd / kg",
        "# PRASETINA",
    )

    assert read_dishes(lines, Layout("price_above", sections={})) == [
        Dish(name="Plata (za 2)", price=4800),
        Dish(name="Urnebes", price=580),
        Dish(name="Pomfrit", price=440),
        Dish(name="PRASETINA", price=2000, size="1000 g"),
    ]


def test_price_glued() -> None:
    lines = _lines(
        "Daska",
        "Pršut, masline · 500 g1.600 RSD",
        "Cezar920 RSD",
        "# Rakije",
        "Zarić — Kosjerić, Srbija",
        "Šljiva",
        "0,03 l320 RSD",
        "Dunja",
        "0,03 l330 RSD",
        "Ostale rakije",
        "Loza",
        "0,03 l230 RSD",
        "# Viski",
        "Jameson",
        "0,03 l299 RSD",
    )

    assert read_dishes(lines, Layout("price_glued", sections={})) == [
        Dish(name="Daska", price=1600, size="500 g"),
        Dish(name="Cezar", price=920),
        Dish(name="Šljiva Zarić", price=320, size="30 ml"),
        Dish(name="Dunja Zarić", price=330, size="30 ml"),
        Dish(name="Loza", price=230, size="30 ml"),
        Dish(name="Jameson", price=299, size="30 ml"),
    ]


def test_columns() -> None:
    lines = _lines(
        "BEZALKOHOLNA PIĆA",
        "ROMERQUELLE        0.33 l   300rsd",
        "LIMUNSKA TRAVA",
        "KAFA                        180rsd",
        "JELOVNIK",
        "DORUČAK",
        "PRŽENICE SA",
        "ŠUNKOM             300 g    1.600rsd",
        "ĆEVAPI             5 kom.   1000rsd",
        "SUPA porcija     440rsd",
    )
    layout = Layout(
        "columns", drinks_start_at=["bezalkoholna pica"], sections={"dorucak": "Doručak"}
    )

    assert read_dishes(lines, layout) == [
        Dish(name="ROMERQUELLE LIMUNSKA TRAVA", price=300, size="330 ml", kind=Kind.DRINK),
        Dish(name="KAFA", price=180, kind=Kind.DRINK),
        Dish(
            name="PRŽENICE SA ŠUNKOM", price=1600, size="300 g", kind=Kind.DRINK, section="Doručak"
        ),
        Dish(name="ĆEVAPI", price=1000, kind=Kind.DRINK, section="Doručak"),
        Dish(name="SUPA", price=440, kind=Kind.DRINK, section="Doručak"),
    ]


def test_dinars_in_row() -> None:
    lines = _lines(
        "Доручак",
        "Кајмак   500гр___490 дин.",  # noqa: RUF001
        "Предјело (150 g) (порција) 1.350 дин.",
        "Српска (мала) (150 g) 400 дин. (велика) (300 g) 600 дин.",
        "Палачинке 2 комада__300 дин.",
        "Туршија (мала) 200 дин. (велика) 1 100 дин.",
        "Проја 2 комада 150 дин.",
        "Виски 12 450 дин.",
        "Ћевапи (10 kom.) 900 дин.",
        "Музика (услуга) 500 дин.",
        "Пића",
        "Лоза (0,03 l) 170 дин. (0,05 l) 200 дин.",
        "Пива",
        "Лав (0,03 l) 250 дин.",
        "Вина",
        "www.menu.example 100 дин.",
        "Прокупац 0,70л___1800 дин.",
    )
    sections = {"dorucak": "Doručak", "pica": "Pića"}

    assert read_dishes(lines, Layout("dinars_in_row", ["pica"], sections=sections)) == [
        Dish(name="Кајмак", price=490, size="500 g", section="Doručak"),
        Dish(name="Предјело", price=1350, size="150 g", section="Doručak"),
        Dish(name="Српска (мала)", price=400, size="150 g", section="Doručak"),
        Dish(name="Српска (велика)", price=600, size="300 g", section="Doručak"),
        Dish(name="Палачинке", price=300, section="Doručak"),
        Dish(name="Туршија (мала)", price=200, section="Doručak"),
        Dish(name="Туршија (велика)", price=1100, section="Doručak"),
        Dish(name="Проја", price=150, section="Doručak"),
        Dish(name="Виски 12", price=450, section="Doručak"),
        Dish(name="Ћевапи", price=900, section="Doručak"),
        Dish(name="Лоза", price=170, size="30 ml", kind=Kind.DRINK, section="Pića"),
        Dish(name="Лоза", price=200, size="50 ml", kind=Kind.DRINK, section="Pića"),
        Dish(name="Лав", price=250, size="300 ml", kind=Kind.DRINK, section="Pića"),
        Dish(name="Прокупац", price=1800, size="700 ml", kind=Kind.DRINK, section="Pića"),
    ]


def test_variants() -> None:
    lines = _lines(
        "580",
        "# kai kata",
        "# 580 DIN",
        "(jaja i sos)",
        "# pad thai",
        "(rezanci)",
        "Piletina",
        "1100.00",
        "škampi",
        "1430.00",
        "pogledaj cene",
        "coca Cola",
        "0,25",
        "250",
        "Espresso",
        "7,2 GR",
        "200",
    )

    assert read_dishes(lines, Layout("variants", sections={})) == [
        Dish(name="Kai kata", price=580),
        Dish(name="Pad thai (piletina)", price=1100),
        Dish(name="Pad thai (škampi)", price=1430),
        Dish(name="Coca Cola", price=250, size="250 ml"),
        Dish(name="Espresso", price=200),
    ]


def test_portions_below() -> None:
    lines = _lines(
        "390",
        "# 01.Ćevapi",
        "550/950 - 640/1.040",
        "Standard: 200gr/400gr",
        "Sa kajmakom: 250gr/500gr",
        "# 02.Pršuta",
        "650",
        "100gr - domaća",
        "# 03.Pasulj posni/sa slaninom",
        "490/750",
        "400gr + meso",
        "# Sveže/suve paprike",
        "740",
        "400gr",
        "# Gulaš",
        "800/900",
        "300gr",
        "# 04.Somun",
        "90",
    )

    assert read_dishes(lines, Layout("portions_below", sections={})) == [
        Dish(name="Ćevapi", price=550, size="200 g"),
        Dish(name="Ćevapi", price=950, size="400 g"),
        Dish(name="Ćevapi sa kajmakom", price=640, size="250 g"),
        Dish(name="Ćevapi sa kajmakom", price=1040, size="500 g"),
        Dish(name="Pršuta", price=650, size="100 g"),
        Dish(name="Pasulj posni", price=490, size="400 g"),
        Dish(name="Pasulj sa slaninom", price=750),
        Dish(name="Sveže/suve paprike", price=740, size="400 g"),
        Dish(name="Gulaš", price=800, size="300 g"),
        Dish(name="Somun", price=90),
    ]


def test_portions_below_in_the_older_rows() -> None:
    lines = _lines(
        "|| Sir 200.gr \u2013 1.280,00",
        "Uštipci 400gr. (aleva, šunka) \u2013 600,00",
        "Pihtije porcija \u2013 200,00",
        "Palačinke 2 kom. \u2013 210,00",
    )

    assert read_dishes(lines, Layout("portions_below")) == [
        Dish(name="Sir", price=1280, size="200 g"),
        Dish(name="Uštipci", price=600, size="400 g"),
        Dish(name="Pihtije", price=200),
        Dish(name="Palačinke", price=210),
    ]


def test_sizes_in_heading() -> None:
    lines = _lines(
        "# Krilca 300/500g",
        "350 / 650 rsd",
        "# Prstići 250g",
        "510 rsd",
        "# Pomfrit",
        "310 rsd",
        "250g, kečap",
        "# Burger",
        "1150 rsd",
        "Govedina 200g, luk",
        "# Onion rings",
        "390 rsd",
    )

    assert read_dishes(lines, Layout("sizes_in_heading", sections={})) == [
        Dish(name="Krilca", price=350, size="300 g"),
        Dish(name="Krilca", price=650, size="500 g"),
        Dish(name="Prstići", price=510, size="250 g"),
        Dish(name="Pomfrit", price=310, size="250 g"),
        Dish(name="Burger", price=1150),
        Dish(name="Onion rings", price=390),
    ]


def test_named_sizes() -> None:
    lines = _lines(
        "# Verde",
        "Pelat, pečurke",
        "Mala 26 · Srednja 36 · Porodična 46760 \u2013 890 \u2013 1320",
        "# Piroška",
        "Jedna veličina950",
    )

    assert read_dishes(lines, Layout("named_sizes", sections={})) == [
        Dish(name="Verde mala", price=760),
        Dish(name="Verde srednja", price=890),
        Dish(name="Verde porodična", price=1320),
        Dish(name="Piroška", price=950),
    ]


def test_heading_or_line() -> None:
    lines = _lines(
        "Početna",
        "# Burgeri",
        "Cena",
        "# Nemiročki burger 610 grama",
        "230 grama mesa, pomfrit 150 grama",
        "820rsd",
        "# 880rsd",
        "# Urnebes",
        "sir, ulje. 200 grama",
        "450",
        "# Vode 0.33L",
        "ROSA",
        "180",
        "FANTA",
        "0.25l/270",
        "NES",
        "190,00 RSD",
    )
    sections = {"burgeri": "Burgeri", "vode": "Vode"}

    assert read_dishes(lines, Layout("heading_or_line", sections=sections)) == [
        Dish(name="Nemiročki burger", price=820, size="610 g", section="Burgeri"),
        Dish(name="Urnebes", price=450, size="200 g", section="Burgeri"),
        Dish(name="ROSA", price=180, size="330 ml", section="Vode"),
        Dish(name="FANTA", price=270, size="250 ml", section="Vode"),
        Dish(name="NES", price=190, size="330 ml", section="Vode"),
    ]


def test_one_line_with_three_choices() -> None:
    lines = _lines("Sladoled 80g (jedan ukus) 280 din", "Preliv mali/srednji/veliki 50/60/70 din")

    assert read_dishes(lines, Layout("one_line")) == [
        Dish(name="Sladoled (jedan ukus)", price=280, size="80 g"),
        Dish(name="Preliv mali", price=50),
        Dish(name="Preliv srednji", price=60),
        Dish(name="Preliv veliki", price=70),
    ]


def test_one_line_with_the_portion_after_a_slash() -> None:
    lines = _lines(
        "Junetina ispod sača3300 rsd/kg",
        "(Juneći vrat)",
        "Sač box550 rsd / 400g",
        "150g svinjetine + somun",
        "Porodični sač1500 rsd/1.1kg",
        "Baklava250 rsd / kom. 150g",
    )

    assert read_dishes(lines, Layout("one_line")) == [
        Dish(name="Junetina ispod sača", price=3300, size="1000 g"),
        Dish(name="Sač box", price=550, size="400 g"),
        Dish(name="Porodični sač", price=1500, size="1100 g"),
        Dish(name="Baklava", price=250, size="150 g"),
    ]


def test_one_line_with_a_wide_gap_before_the_price() -> None:
    lines = _lines("Kajgana sa dimljenim lososom," + " " * 100 + "1300 rsd")

    assert read_dishes(lines, Layout("one_line")) == [
        Dish(name="Kajgana sa dimljenim lososom", price=1300)
    ]


def test_one_line_in_the_older_layout() -> None:
    lines = _lines("Irska čorba", "280 RSD", "# Irska čorba", "junetina", "Bez jela", "300 RSD")

    assert read_dishes(lines, Layout("one_line", sections={}))[0] == Dish(
        name="Irska čorba", price=280
    )


def test_a_title_that_is_an_ordinary_line_is_no_dish() -> None:
    lines = _lines("Vinjak", "0.03l", "200 RSD", "Viski", "Jameson", "0.03l", "320 RSD")
    layout = Layout("price_below", sections={"viski": "Viski"}, plain_titles=True)

    assert read_dishes(lines, layout) == [
        Dish(name="Vinjak", price=200, size="30 ml"),
        Dish(name="Jameson", price=320, size="30 ml", section="Viski"),
    ]


def test_price_in_heading() -> None:
    lines = _lines(
        "# 100,00 din.",
        "# Sarma / Sarma",
        "# Musaka/ Moussaka",
        "0,300 kg.",
        "# 780,00 din.",
        "# Specijalitet ``Galija``",
        "# 3250,00 din.",
        "# Smuđ",
        "# 00,00 din.",
    )

    assert read_dishes(lines, Layout("price_in_heading", sections={})) == [
        Dish(name="Musaka", price=780, size="300 g"),
        Dish(name='Specijalitet "Galija"', price=3250),
        Dish(name="Smuđ", price=0),
    ]


def test_price_in_heading_with_choices() -> None:
    lines = _lines(
        "# PIZZERIA",
        "# VESUVIO",
        "Pelat",
        "# MALA",
        "# 879,00 RSD",
        "Naruči",
        "# Odaberite dodatke",
        "Masline (+110 RSD) - +",
        "# PORODICNA",
        "# 1.929,00 RSD",
        "Naruči",
        "Dodaj u korpu",
        "# NJOKE",
        "# 300G",
        "# 639,00 RSD",
        "Naruči",
        "Dodaj u korpu",
        "# LEPINJA",
        "# 99,00 RSD",
        "Dodaj u korpu",
        "# WAFL",
        "Krem",
        "# 1/2 WAFL",
        "# 509,00 RSD",
        "Naruči",
    )

    assert read_dishes(lines, Layout("price_in_heading", sections={})) == [
        Dish(name="VESUVIO mala", price=879),
        Dish(name="VESUVIO porodična", price=1929),
        Dish(name="NJOKE", price=639, size="300 g"),
        Dish(name="LEPINJA", price=99),
        Dish(name="1/2 WAFL", price=509),
    ]


def test_whole_and_half() -> None:
    lines = _lines(
        "100 RSD",
        "# OMLET",
        "380 RSD",
        "Cela porcija, Pola porcije",
        "# BIFTEK SALATA",
        "800 RSD \N{EN DASH} 1 080 RSDRaspon cena: od 800 RSD do 1 080 RSD",
        "Cela porcija, Pola porcije",
        "# CEZAR SALATA",
        "490 RSD",
    )

    assert read_dishes(lines, Layout("whole_and_half", sections={})) == [
        Dish(name="OMLET", price=380),
        Dish(name="BIFTEK SALATA", price=1080),
        Dish(name="BIFTEK SALATA (pola porcije)", price=800),
    ]


def test_standard_and_family() -> None:
    lines = _lines(
        "# Margherita",
        "750 din 1,400 din",
        "Paradajz sos",
        "# Hrono pizza",
        "/ din",
        "# Capricciosa mala",
        "440 din",
        "dodatak za standardne pice - 150 din",
        "# Slatke palačinke",
        "(porcija od 2 komada)",
        "Nutella, plazma - 350 din",
        "# Tzatziki salata",
        "(porcija od 250g)",
        "300 din",
    )

    assert read_dishes(lines, Layout("standard_and_family", sections={})) == [
        Dish(name="Margherita standardna", price=750),
        Dish(name="Margherita porodična", price=1400),
        Dish(name="Capricciosa mala", price=440),
        Dish(name="Slatke palačinke: Nutella, plazma", price=350),
        Dish(name="Tzatziki salata", price=300, size="250 g"),
    ]


def test_price_on_its_own_now() -> None:
    lines = _lines("Kajmak 200g", "Kajmak", "650 RSD")

    assert read_dishes(lines, Layout("price_on_its_own")) == [
        Dish(name="Kajmak", price=650, size="200 g")
    ]


def test_price_on_its_own_in_the_layout_of_2025() -> None:
    lines = _lines(
        "# Bečka šnicla",
        "# 1000din",
        "400g(svinjski file)",
        "# Prženija 250g",
        "# 450din",
        "(paprika, paradajz, jaja)",
        "Stara Sokolova",
        "(šljiva, dunja,",
        "viljamovka)",
        "300din",
        "0,03l",
        "Sladoled",
        "100din",
    )

    assert read_dishes(lines, Layout("price_on_its_own", sections={})) == [
        Dish(name="Bečka šnicla", price=1000, size="400 g"),
        Dish(name="Prženija", price=450, size="250 g"),
        Dish(name="Stara Sokolova", price=300, size="30 ml"),
        Dish(name="Sladoled", price=100),
    ]


def test_price_on_its_own_in_the_first_layout() -> None:
    lines = _lines(
        "Ouzo 0,03130",
        "Knjaz Miloš 1/1130",
        "Guarana150",
        "# Roštilj",
        "170 220",
        "Pljeskavica 150 gr / 200 gr",
        "Burger 150 gr / 200 gr",
        "300",
        "Pečurke 200 gr / 400 gr",
        "350",
    )

    assert read_dishes(lines, Layout("price_on_its_own", sections={})) == [
        Dish(name="Ouzo", price=130, size="30 ml"),
        Dish(name="Knjaz Miloš", price=130, size="1000 ml"),
        Dish(name="Guarana", price=150),
        Dish(name="Pljeskavica", price=170, size="150 g"),
        Dish(name="Pljeskavica", price=220, size="200 g"),
        Dish(name="Pečurke", price=300, size="200 g"),
    ]


def test_from_picture() -> None:
    lines = _lines(
        "# Predjela",
        "_ PROJA S SIROM - 450 RSD",
        "SIR, 80 g SIRA,",
        "JAJA, 300GR",
        "# Pice",
        "1510 Rso 33 cm",
        "» srpska pica",
        "990 eso 24 cm",
        "# Salate",
        "300",
        "Šopska salata",
        "(sa sirom)",
        "420",
        "Chivas 18 940",
        "Tavče 4 g 500",
        "sa kobasicom",
        "SARME por. 620 rsi",
        "Vinjak XO xx 660",
        "7Up o,25 250",
    )

    assert read_dishes(lines, Layout("from_picture")) == [
        Dish(name="PROJA S SIROM", price=450, size="300 g", section="Predjela"),
        Dish(name="srpska pica", price=1510, section="Pice"),
        Dish(name="srpska pica (manja)", price=990, section="Pice"),
        Dish(name="Šopska salata", price=420, section="Salate"),
        Dish(name="Chivas 18", price=940, section="Salate"),
        Dish(name="Tavče", price=500, section="Salate"),
        Dish(name="SARME", price=620, section="Salate"),
        Dish(name="Vinjak XO", price=660, section="Salate"),
        Dish(name="7Up", price=250, section="Salate"),
    ]


def test_from_picture_where_prices_say_the_currency() -> None:
    lines = _lines("Сомун 220 комад", "100 дин", "Гулаш 350 900 дин", "Супа", "300 дин")

    assert [(dish.name, dish.price) for dish in read_dishes(lines, Layout("from_picture"))] == [
        ("Сомун 220 комад", 100),
        ("Гулаш", 900),
        ("Супа", 300),
    ]


def test_dots_between() -> None:
    lines = _lines(
        "Prijatno",
        "Ajvar. . . . . . 150gr . . . . . 480.00",
        "Daska sirevi . . . . 500gr . . . . 1.500.00",
        "File na žaru . . . . 300gr . . . 1100.00",
        "Sarma . . . . 1kom 120gr . . . . 200.00",
        "Lepinja . . . . kom. . . . . . 60.00",
        "Cezar salata. . . . ____gr . . . . 750.00",
        "Jagnjeće pečenje . . . . 1kg . . . . ______",
        "Krstač, 13. Juli Podgorica . . . . suvo belo vino . 0,75 . 1.200,00",
        "Tamno Nikšičko . . . . 0.50/0.33 . . . . 200.00",
        "Rubin Rose. . . . 1/1. . . . 800,00",
        "Domaća supa . . . . 250.00",
        "Pihtije..........................400g..............520din.",
        "Bela veшалca.......,0,03l......1000 din.",  # noqa: RUF001 - Cyrillic on purpose
        "Nes kafe.......................200 din.",
        "Etno pica.........porcija..............____ din.",
    )

    assert read_dishes(lines, Layout("dots_between")) == [
        Dish(name="Ajvar", price=480, size="150 g"),
        Dish(name="Daska sirevi", price=1500, size="500 g"),
        Dish(name="File na žaru", price=1100, size="300 g"),
        Dish(name="Sarma", price=200, size="120 g"),
        Dish(name="Lepinja", price=60),
        Dish(name="Cezar salata", price=750),
        Dish(name="Krstač, 13. Juli Podgorica", price=1200, size="750 ml"),
        Dish(name="Tamno Nikšičko", price=200),
        Dish(name="Rubin Rose", price=800, size="1000 ml"),
        Dish(name="Domaća supa", price=250),
        Dish(name="Pihtije", price=520, size="400 g"),
        Dish(name="Bela veшалca", price=1000, size="30 ml"),  # noqa: RUF001
        Dish(name="Nes kafe", price=200),
    ]


def test_side_by_side() -> None:
    lines = _lines(
        "SOKOVI                             PRIRODNI SOKOVI",
        "Cockta 0,275                 220   Ceđena narandža 0,2                        330",
        "Cedevita zova 0,25          190   Ceđeni mix (narandža, grejp) 0,2 390",
        "Coca Cola Zero 0,25          230   DODACI",
        "TOČENO PIVO                    Tequila 0,03                230",
        "Tamjanika 0,7           1850   Ouzo 0,03                   190",
        "KROMPIRIĆI",
        "Pomfrit - 150g/300g                                                        220/370",
        "KRILCA KLASIK - 500g/ 1kg                                                 730/1350",
        "PILETINA U SUSAMU - 150g/300g/500g                                      290/550/890",
        "Omlet šunka/pančeta                                                        340/360",
        "3 jaja, šunka/pančeta, kačkavalj, hleb",
        "Omlet sa šunkom                                                            340/360",
        "Pekarski krompir - 150/300g                                                220/370",
    )

    assert read_dishes(lines, Layout("side_by_side")) == [
        Dish(name="Cockta", price=220, size="275 ml"),
        Dish(name="Ceđena narandža", price=330, size="200 ml"),
        Dish(name="Cedevita zova", price=190, size="250 ml"),
        Dish(name="Ceđeni mix (narandža, grejp)", price=390, size="200 ml"),
        Dish(name="Coca Cola Zero", price=230, size="250 ml"),
        Dish(name="Tequila", price=230, size="30 ml"),
        Dish(name="Tamjanika", price=1850, size="700 ml"),
        Dish(name="Ouzo", price=190, size="30 ml"),
        Dish(name="Pomfrit", price=220, size="150 g"),
        Dish(name="Pomfrit", price=370, size="300 g"),
        Dish(name="KRILCA KLASIK", price=730, size="500 g"),
        Dish(name="KRILCA KLASIK", price=1350, size="1000 g"),
        Dish(name="PILETINA U SUSAMU", price=290, size="150 g"),
        Dish(name="PILETINA U SUSAMU", price=550, size="300 g"),
        Dish(name="PILETINA U SUSAMU", price=890, size="500 g"),
        Dish(name="Omlet šunka", price=340),
        Dish(name="Omlet pančeta", price=360),
    ]


def test_name_and_translation() -> None:
    lines = _lines(
        "Hladna predjela",
        "Beli sir 250g",
        "White Cheese",
        "500 din.",
        "Tartar tuna 200g",
        "1200 din.",
        "300 din.",
        "Cold Appetize",
        "Morska riba",
        "Škarpina 1kg",
        "Red Scorpionfish                2500 din.",
    )
    sections = {"hladna predjela": "Hladna predjela", "morska riba": "Morska riba"}

    assert read_dishes(lines, Layout("name_and_translation", sections=sections)) == [
        Dish(name="Beli sir", price=500, size="250 g", section="Hladna predjela"),
        Dish(name="Tartar tuna", price=1200, size="200 g", section="Hladna predjela"),
        Dish(name="Škarpina", price=2500, size="1000 g", section="Morska riba"),
    ]


def test_spaced_digits() -> None:
    lines = _lines(
        "Pepsi 0,25l                  2 3 0 , 00   Bi",
        "Biftek salata                1 .1 0 0 , 0 0",
        "Biftek - 150 gr, mocarela",
        "Lazanje                      1 . 1 5 0 , 00",
        "Rolovane suve šljive",
        "u pančeti punjene plavim sirom        7 8 0 , 00",
        "Rose                 0,75     2.600,00",
        "/MERLOT/             0,125      450,00",
        "Jaje                           0 7 0 , 00",
    )

    assert read_dishes(lines, Layout("spaced_digits")) == [
        Dish(name="Pepsi", price=230, size="250 ml"),
        Dish(name="Biftek salata", price=1100),
        Dish(name="Lazanje", price=1150),
        Dish(name="Rolovane suve šljive u pančeti punjene plavim sirom", price=780),
        Dish(name="Rose", price=2600, size="750 ml"),
        Dish(name="Jaje", price=70),
    ]


def test_portions_in_row() -> None:
    lines = _lines(
        "ĆEVAPI                 200/300g     930/1.250 din",
        "MORAVSKA SALATA 250g/350g           390/490 din",
        "PASULJ 400g                          400 din",
        "LJUTE PAPRIČICE kom                   50 din",
        "TELEFON ZA REZERVACIJE         060 623 2359",
    )

    assert read_dishes(lines, Layout("portions_in_row")) == [
        Dish(name="ĆEVAPI", price=930, size="200 g"),
        Dish(name="ĆEVAPI", price=1250, size="300 g"),
        Dish(name="MORAVSKA SALATA", price=390, size="250 g"),
        Dish(name="MORAVSKA SALATA", price=490, size="350 g"),
        Dish(name="PASULJ", price=400, size="400 g"),
        Dish(name="LJUTE PAPRIČICE", price=50),
    ]


def test_category_below() -> None:
    lines = _lines(
        "Salate",
        "500 din",
        "# Tuna 350/550G",
        "PARADAJZ, KOMADI TUNE",
        "890/1.050din",
        "Salate",
        "# Espresso",
        "150 din",
        "Kafe",
        "# Čizkejk",
        "320 din",
        "Slatkiši",
    )
    layout = Layout("category_below", drinks_start_at=["kafe"], sections={})

    assert read_dishes(lines, layout) == [
        Dish(name="Tuna", price=890, size="350 g", section="Salate"),
        Dish(name="Tuna", price=1050, size="550 g", section="Salate"),
        Dish(name="Espresso", price=150, kind=Kind.DRINK, section="Kafe"),
        Dish(name="Čizkejk", price=320, section="Slatkiši"),
    ]


def test_category_and_price() -> None:
    lines = _lines(
        "# Burgeri",
        "Prikazano je svih 3 rezultata",
        "# (novo) Kraba burger (posno)",
        "Burgeri 1.090,00 рсд",
        "# Somun",
        "Burgeri, Pileće meso 70,00 рсд",
        "# (novo i posno) Tuna baget 300g",
        "Bela vina 0,75l 890,00 рсд",
        "# Domaća pita",
        "390 din. Dodaj u korpu",
        "# Lepinja",
        "Burgeri 1.090,00 рсд 890,00 рсд",
        "# Pogača",
        "Burgeri 540,00 рсд sada 490,00 рсд na akciji",
        "Ukupno 0,00 рсд",
    )

    assert read_dishes(lines, Layout("category_and_price", sections={"burgeri": "Burgeri"})) == [
        Dish(name="Kraba burger (posno)", price=1090, section="Burgeri"),
        Dish(name="Somun", price=70, section="Burgeri"),
        Dish(name="(posno) Tuna baget", price=890, size="300 g", section="Burgeri"),
        Dish(name="Domaća pita", price=390, section="Burgeri"),
        Dish(name="Lepinja", price=1090, section="Burgeri"),
        Dish(name="Pogača", price=540, section="Burgeri"),
    ]


def test_price_over_name() -> None:
    lines = _lines(
        "# Roštilj",
        "350 RSD",
        "Pileći batak 250g",
        "Radno vreme",
        "640 RDS     Pileće belo, kačkavalj,",
        "zelena salata",
        "KNAPP! PIVSKI WRAP 300g",
        "slanina      50 RSD",
        "Kifla sa svime      1.200 RSD",
    )

    assert read_dishes(lines, Layout("price_over_name")) == [
        Dish(name="Pileći batak", price=350, size="250 g", section="Roštilj"),
        Dish(name="KNAPP! PIVSKI WRAP", price=640, size="300 g", section="Roštilj"),
        Dish(name="slanina", price=50, section="Roštilj"),
        Dish(name="Kifla sa svime", price=1200, section="Roštilj"),
    ]


def test_mistakes_in_the_menu() -> None:
    lines = _lines(
        "# Paste",
        "Pesto 400g, 490 din",
        "# Salate",
        "Cezar, 150 din",
        "# Dodaci",
        "Kulen 450g, 180 din",
    )
    mistakes = {"Salate": Mistake.PRICES, "Dodaci": Mistake.PORTIONS}

    assert read_dishes(lines, Layout("one_line", mistakes=mistakes)) == [
        Dish(name="Pesto", price=490, size="400 g", section="Paste"),
        Dish(name="Kulen", price=180, section="Dodaci"),
    ]


def test_with_allergens() -> None:
    lines = _lines(
        "2 jaja, somun           JOGURT                 95,00",
        "Petica M          5 kom          595, 00",
        "Desetka XL 10 kom                965, 00",
        "Integralni somun    Kajmak",
        "+ 50,00        + 220,00",
        "PASULJ A, L           625,    00     BEČKI A, C     M/V       725,00 / 965,00",
        "RAMSTEK          1.695,00",
        "KOBASICA A, C, G M / V 745,00/ 995,00",
        "Somun 150g / 300g A       95, 00 / 185, 00",
        "Somun od integralnog      145, 00 / 285, 00",
        "Tartar sos 40g M VEGE!    90, 00",
        "1 ili 3 kugle sladoleda G      195,00 / 385,00",
        "Doja, Roze 0,15/ 0,75       385, 00 / 1925, 00",
        "Elegantno roze vino         645,00     645,00",
    )

    assert read_dishes(lines, Layout("with_allergens")) == [
        Dish(name="JOGURT", price=95),
        Dish(name="Petica M 5 kom", price=595),
        Dish(name="Desetka XL 10 kom", price=965),
        Dish(name="PASULJ", price=625),
        Dish(name="BEČKI (mala)", price=725),
        Dish(name="BEČKI (velika)", price=965),
        Dish(name="RAMSTEK", price=1695),
        Dish(name="KOBASICA (mala)", price=745),
        Dish(name="KOBASICA (velika)", price=995),
        Dish(name="Somun", price=95, size="150 g"),
        Dish(name="Somun", price=185, size="300 g"),
        Dish(name="Somun od integralnog (mala)", price=145),
        Dish(name="Somun od integralnog (velika)", price=285),
        Dish(name="Tartar sos", price=90, size="40 g"),
        Dish(name="1 kugle sladoleda", price=195),
        Dish(name="3 kugle sladoleda", price=385),
        Dish(name="Doja, Roze", price=385, size="150 ml"),
        Dish(name="Doja, Roze", price=1925, size="750 ml"),
    ]


def test_labelled_price() -> None:
    lines = _lines(
        "# Meni",
        "Samo kod nas",
        "Svakog dana",
        "# Velika pljeskavica",
        "400g",
        "Price1,000.00 RSD",
        "# Vitaminska",
        "(Kupus, krastavac) 200g",
        "Price380.00 RSD",
        "# Butter Chicken",
        "# Piletina u sosu, 2 vrste",
        "Cena: 860,00 RSD",
        "# Mysore Pak",
        "Cena: 180 RSD 100g",
        "# Pivo",
        "0,33l",
        "Price100.00 RSD",
        "# Hvala",
        "# Kafe",
        "domaća",
        "Price99.90 RSD",
        "# Rakija",
        "Price1,050.50 RSD",
    )
    layout = Layout("labelled_price", sections={"meni": "Jela", "pivo": "Piće", "kafe": "Kafa"})

    assert read_dishes(lines, layout) == [
        Dish(name="Velika pljeskavica", price=1000, size="400 g", section="Jela"),
        Dish(name="Vitaminska", price=380, size="200 g", section="Jela"),
        Dish(name="Butter Chicken", price=860, section="Jela"),
        Dish(name="Mysore Pak", price=180, size="100 g", section="Jela"),
        Dish(name="Pivo", price=100, size="330 ml", section="Piće"),
        Dish(name="Kafe", price=99, section="Kafa"),
        Dish(name="Rakija", price=1050, section="Kafa"),
    ]


def test_by_diameter() -> None:
    lines = _lines(
        "# Pizza",
        "1",
        "# Totti (Capricciosa)",
        "# popularno",
        "# Pelat, Masline",
        "25",
        "cm",
        "520 din",
        "33",
        "cm",
        "840 din",
        "50",
        "cm",
        "1.290 din",
        "# Omleti",
        "1",
        "# Jaja L",
        "# 3 jaja, Hleb",
        "230 din",
    )
    sections = {"pizza": "Pizza", "omleti": "Omleti"}

    assert read_dishes(lines, Layout("by_diameter", sections=sections)) == [
        Dish(name="Totti (Capricciosa) 25 cm", price=520, section="Pizza"),
        Dish(name="Totti (Capricciosa) 33 cm", price=840, section="Pizza"),
        Dish(name="Totti (Capricciosa) 50 cm", price=1290, section="Pizza"),
        Dish(name="Jaja L", price=230, section="Omleti"),
    ]


def test_glued_at_end() -> None:
    lines = _lines(
        "ESPRESSO SA MLEKOM / ESPRESSO WITH MILK 7,5G190,00",
        "ČAJ / TEA180,00",
        "🇯🇵 JAPAN / JAPAN",
        "ASAHI DRY (VOL. 5,0%) 0,33L340,00",
        "AMONG OTHERS (VOL. 0.5%)440,00",
        "REBRA & PEKARSKI / RIBS AND POTATOES 300G & 150G 1460,00",
        "KOLENICA / PORK KNUCKLE1.460,00",
        "ZEMIČKA / BREAD (komad)80,00",
    )

    assert read_dishes(lines, Layout("glued_at_end")) == [
        Dish(name="ESPRESSO SA MLEKOM", price=190, size="7.5 g"),
        Dish(name="ČAJ", price=180),
        Dish(name="ASAHI DRY", price=340, size="330 ml"),
        Dish(name="AMONG OTHERS", price=440),
        Dish(name="REBRA & PEKARSKI", price=1460, size="300 g"),
        Dish(name="KOLENICA", price=1460),
        Dish(name="ZEMIČKA", price=80),
    ]


def test_piece_and_whole() -> None:
    lines = _lines(
        "# Pite",
        "1. SIR ........ 1/4 170 din 1/1 650 din",
        "1. SIR ........ 1/4 170 din 1/1 650 din",
        "2. MESO     1/4 200 din",
        "800 din",
        "3. ZELJE",
        "300 din",
        "# Pice",
        "PIZZA 32cm",
        "250",
        "900 din",
        "1. Kapričoza",
        "2. Vezuvio",
        "250 din 900 din",
        "270 din 950 din",
        "# Pastrmajlija",
        "Pastrmajlija",
        "700 din",
        "700 din",
        "# Lepinje",
        "1. Mala   300 din",
        "2. Srednja   300 din",
        "3. Velika   1/4 170 din 1/1 320 din",
        "4. Porodična   850 din",
        "# Napomena",
        "Hvala na poseti",
    )

    assert [
        (dish.section, dish.name, dish.price)
        for dish in read_dishes(lines, Layout("piece_and_whole"))
    ] == [
        ("Pite", "SIR", 650),
        ("Pite", "SIR (komad)", 170),
        ("Pite", "MESO", 800),
        ("Pite", "MESO (komad)", 200),
        ("Pite", "ZELJE", 300),
        ("Pice", "Kapričoza 32 cm", 900),
        ("Pice", "Kapričoza 32 cm (komad)", 250),
        ("Pice", "Vezuvio 32 cm", 950),
        ("Pice", "Vezuvio 32 cm (komad)", 270),
        ("Pastrmajlija", "Pastrmajlija", 700),
        ("Lepinje", "Mala", 300),
        ("Lepinje", "Srednja", 300),
        ("Lepinje", "Velika", 320),
        ("Lepinje", "Velika (komad)", 170),
        ("Lepinje", "Porodična", 850),
    ]


def test_a_price_missing_for_a_piece_or_whole_is_not_guessed() -> None:
    lines = _lines("# Sokovi", "1. Pepsi", "2. Fanta", "200 din")

    with pytest.raises(ValueError, match="2 names do not fit 1 prices: Pepsi, Fanta"):
        read_dishes(lines, Layout("piece_and_whole"))


def test_price_columns() -> None:
    lines = _lines(
        "Kontakt",
        "300 RSD",
        "# Pice",
        "Pizza Sastojci M L XL XXL",
        "Margarita",
        "Pelat, kačkavalj, origano",
        "300 RSD",
        "490 RSD",
        "800 RSD",
        "1090 RSD",
        "Kalcona",
        "Pelat, kačkavalj, pavlaka",
        "—",
        "600 RSD",
        "1050 RSD",
        "1500 RSD",
        "Kraljica",
        "Pelat, šunka, jaje",
        "—",
        "500 RSD",
        "1000 RSD",
        "1550 / 2500* RSD",
        "# Sendviči",
        "Sendvič Sastojci Cena L XL XXL",
        "Pohovani kačkavalj u somunu / tortilji",
        "Somun ili tortilja, kačkavalj",
        "400 / 490 RSD",
        "600 RSD",
        "1050 RSD",
        "1500 RSD",
        "Riblji štapići u somunu / tortilji",
        "Riblji štapići, tartar",
        "450 RSD",
        "600 RSD",
        "Somun",
        "—",
        "40 RSD",
        "—",
        "# Porcije",
        "Stavka Sastojci Cena",
        "Pomfrit",
        "200g",
        "200 RSD",
    )

    assert read_dishes(lines, Layout("price_columns")) == [
        Dish(name="Margarita M", price=300, section="Pice"),
        Dish(name="Margarita L", price=490, section="Pice"),
        Dish(name="Margarita XL", price=800, section="Pice"),
        Dish(name="Margarita XXL", price=1090, section="Pice"),
        Dish(name="Kalcona L", price=600, section="Pice"),
        Dish(name="Kalcona XL", price=1050, section="Pice"),
        Dish(name="Kalcona XXL", price=1500, section="Pice"),
        Dish(name="Kraljica M", price=500, section="Pice"),
        Dish(name="Kraljica L", price=1000, section="Pice"),
        Dish(name="Kraljica XL", price=1550, section="Pice"),
        Dish(name="Kraljica XXL", price=2500, section="Pice"),
        Dish(name="Pohovani kačkavalj u somunu", price=400, section="Sendviči"),
        Dish(name="Pohovani kačkavalj u tortilji", price=490, section="Sendviči"),
        Dish(name="Riblji štapići u somunu/tortilji", price=450, section="Sendviči"),
        Dish(name="Somun", price=40, section="Sendviči"),
        Dish(name="Pomfrit", price=200, size="200 g", section="Porcije"),
    ]


def test_price_after_size() -> None:
    lines = _lines(
        "Od nas za vas",
        "# 01 Burgeri",
        "# Classic Burger Bestseller",
        "Od570 RSD",
        "Single1×70 g570 RSD",  # noqa: RUF001
        "Double-Double4×70 g1.040 RSD",  # noqa: RUF001
        "# 02 Prilozi",
        "Sweet Potato 250g410 RSD",
        "Nuggets 12 kom (BBQ / Cezar sos)680 RSD",
        "Dimljeni sir 15g60 RSD",
        "# 05 Piće",
        "Coca-Cola 0.25120 RSD",
        "# 06 Dezert",
        "Pistachio Mousse550 RSD Nađi nas",
    )
    sections = {"burgeri": "Burgeri", "prilozi": "Prilozi", "pice": "Piće", "dezert": "Dezert"}
    layout = Layout(
        "price_after_size", sections=sections, drinks_start_at=["pice"], food_starts_at=["dezert"]
    )

    assert read_dishes(lines, layout) == [
        Dish(name="Classic Burger single", price=570, section="Burgeri"),
        Dish(name="Classic Burger double-double", price=1040, section="Burgeri"),
        Dish(name="Sweet Potato", price=410, size="250 g", section="Prilozi"),
        Dish(name="Nuggets 12 kom", price=680, section="Prilozi"),
        Dish(name="Dimljeni sir", price=60, size="15 g", section="Prilozi"),
        Dish(name="Coca-Cola", price=120, size="250 ml", kind=Kind.DRINK, section="Piće"),
        Dish(name="Pistachio Mousse", price=550, section="Dezert"),
    ]


def test_price_and_sale() -> None:
    lines = _lines(
        "# Pivo",
        "# Matador",
        "# 360 rsd / 450 rsd",
        "Pikantno pivo sa 6 vrsta hmelja.",
        "# Nefiltrirano 0.3 / 0.5 / 1l",
        "# 290 rsd / 380 rsd / 710 rsd",
        "# Sunshine",
        "# 0.33l / 500 RSD | 0.5l / 550 RSD",
        "# Doručak",
        "Tost klasik 320 RSD 290 RSDhleb, 2 jaja",
        "Protein +650 RSD180gr piletine",
        "Nachos (za 2 osobe)Novo 740 RSD",
        "Kobasica 150gr / 300gr 420 RSD / 760 RSD100% juneća",
        "# Piće",
        "Monster 0.5 400",
        "Vinjak 5 330 RSD",
    )
    sections = {"pivo": "Pivo", "dorucak": "Doručak", "pice": "Piće"}
    layout = Layout(
        "price_and_sale",
        sections=sections,
        drinks_start_at=["pivo", "pice"],
        food_starts_at=["dorucak"],
    )

    assert read_dishes(lines, layout) == [
        Dish(name="Matador malo", price=360, kind=Kind.DRINK, section="Pivo"),
        Dish(name="Matador veliko", price=450, kind=Kind.DRINK, section="Pivo"),
        Dish(name="Nefiltrirano", price=290, size="300 ml", kind=Kind.DRINK, section="Pivo"),
        Dish(name="Nefiltrirano", price=380, size="500 ml", kind=Kind.DRINK, section="Pivo"),
        Dish(name="Nefiltrirano", price=710, size="1000 ml", kind=Kind.DRINK, section="Pivo"),
        Dish(name="Sunshine", price=500, size="330 ml", kind=Kind.DRINK, section="Pivo"),
        Dish(name="Sunshine", price=550, size="500 ml", kind=Kind.DRINK, section="Pivo"),
        Dish(name="Tost klasik", price=320, section="Doručak"),
        Dish(name="Protein", price=650, section="Doručak"),
        Dish(name="Nachos (za 2 osobe)", price=740, section="Doručak"),
        Dish(name="Kobasica", price=420, size="150 g", section="Doručak"),
        Dish(name="Kobasica", price=760, size="300 g", section="Doručak"),
        Dish(name="Monster", price=400, size="500 ml", kind=Kind.DRINK, section="Piće"),
        Dish(name="Vinjak 5", price=330, kind=Kind.DRINK, section="Piće"),
    ]


def test_price_and_sale_needs_as_many_sizes_as_prices() -> None:
    lines = _lines("# Pivo 0.3 / 0.5 / 1l", "# 290 rsd / 710 rsd")

    with pytest.raises(ValueError, match="zip"):
        read_dishes(lines, Layout("price_and_sale", sections={}))


def test_prices_in_headings() -> None:
    lines = _lines(
        "# Giros",
        "#standard",
        "# Svinjski giros",
        "# 350g / 450g",
        "svinjsko meso, tortilja, pomfrit",
        "# 480 RSD / 680 RSD",
        "# Tortilja",
        "# 560 rsd",
        "# Nuggetsi (6/9 kom)",
        "# 350g / 450g",
        "# 595 RSD / 690 RSD",
        "# Pomfrit (Mali / veliki)",
        "# 150g / 250g",
        "# 220 rsd / 280 rsd",
        "# Krilca (mala / velika)",
        "# 390 RSD",
    )

    assert read_dishes(lines, Layout("prices_in_headings", sections={"giros": "Giros"})) == [
        Dish(name="Svinjski giros", price=480, size="350 g", section="Giros"),
        Dish(name="Svinjski giros", price=680, size="450 g", section="Giros"),
        Dish(name="Tortilja", price=560, section="Giros"),
        Dish(name="Nuggetsi (6 kom)", price=595, size="350 g", section="Giros"),
        Dish(name="Nuggetsi (9 kom)", price=690, size="450 g", section="Giros"),
        Dish(name="Pomfrit (mali)", price=220, size="150 g", section="Giros"),
        Dish(name="Pomfrit (veliki)", price=280, size="250 g", section="Giros"),
        Dish(name="Krilca (mala/velika)", price=390, section="Giros"),
    ]


def test_portion_headings() -> None:
    lines = _lines(
        "650.00дин",
        "# Predjela",
        "# Selekcija sireva",
        "1,090.00дин",
        "Kravlji sir / koziji sir",
        "# 240g",
        "# Daska",
        "2,390.00дин",
        "# velika (600g)2,390.00дин",
        "# mala (300g)1,390.00дин",
        "# Ćevapi",
        "# 5kom/150g295.00дин",
        "# 10kom/300g590.00дин",
        "# Prebranac",
        "400.00дин",
        "# Baklava",
        "350.00дин",
    )

    assert read_dishes(lines, Layout("portion_headings", sections={"predjela": "Predjela"})) == [
        Dish(name="Selekcija sireva", price=1090, size="240 g", section="Predjela"),
        Dish(name="Daska", price=2390, size="600 g", section="Predjela"),
        Dish(name="Daska", price=1390, size="300 g", section="Predjela"),
        Dish(name="Ćevapi", price=295, size="150 g", section="Predjela"),
        Dish(name="Ćevapi", price=590, size="300 g", section="Predjela"),
        Dish(name="Prebranac", price=400, section="Predjela"),
        Dish(name="Baklava", price=350, section="Predjela"),
    ]


def test_from_picture_with_prices_that_do_not_end_in_0() -> None:
    lines = [
        Line(text="1549", odd_price=True),
        Line(text="Capricciosa", odd_price=True),
        Line(text="989", odd_price=True),
        Line(text="Supa 400"),
        Line(text="1 UP 0.25 250"),
    ]

    assert read_dishes(lines, Layout("from_picture")) == [
        Dish(name="Capricciosa", price=1549),
        Dish(name="Capricciosa (manja)", price=989),
        Dish(name="Supa", price=400),
        Dish(name="UP", price=250, size="250 ml"),
    ]
