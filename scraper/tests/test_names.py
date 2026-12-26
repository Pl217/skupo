import pytest

from skupo.names import clean, key, price_in, section_name, size_in, without_price


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Pljeskavica 250 g", "pljeskavica"),
        ("12. Čorba od  Ražnjića / Soup", "corba od raznjica"),
        ("Ћевапи са луком 0,3 kg", "cevapi sa lukom"),  # noqa: RUF001 - Cyrillic on purpose
        ("Đuveč, Њоке, Џигерица", "djuvec njoke dzigerica"),
        ("Ćevapi (10 kom)", "cevapi 10 kom"),
        ("Ćevapi (5 kom)", "cevapi 5 kom"),
        ("Bela daska za 2 osobe", "bela daska za 2 osobe"),
        ("Chivas 12 Y.O.", "chivas 12 y o"),
        ("Havana 7 años", "havana 7 a os"),
        ("Vinjak 5YO", "vinjak 5 yo"),
    ],
)
def test_key_ignores_spelling_differences(name: str, expected: str) -> None:
    assert key(name) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Biftek 0.25 kg", "250 g"),
        ("Biftek 0,400 g", "400 g"),
        ("Tuna stek 300 kg", "300 g"),
        ("Rakija 0,03 l", "30 ml"),
        ("Pivo 33cl", "330 ml"),
        ("Кобасице 310 г", "310 g"),  # noqa: RUF001 - Cyrillic on purpose
        ("Supa 300 ml, hleb 50 g", "300 ml"),
        ("Vinjak 0,03", "30 ml"),
        ("Burger 610 grama", "610 g"),
        ("Heineken 0.0", None),
        ("Pivo 0,0 l", None),
        ("Pivo 0,0 % 0,33 l", "330 ml"),
        ("Pivo 0,5 %", None),
        ("Pizza 32 cm", None),
        ("5 gurmana", None),
    ],
)
def test_size_in(text: str, expected: str | None) -> None:
    assert size_in(text) == expected


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Gulaš ......... 5", "Gulaš"),
        ("Pohovani sir / Fried cheese", "Pohovani sir"),
        ("Karađorđeva (300g)", "Karađorđeva"),
        ("Merlo - alk. 14% vol", "Merlo"),
        ("3. Vinjak \N{EN DASH} 0,03", "Vinjak"),
        ("Burrata (circa 150gr)", "Burrata"),
        ("Dert (Kabernet...", "Dert"),
        ("Srpska Ø32cm", "Srpska"),
        ("BLACK MAGIC☕🪄", "BLACK MAGIC"),
        ("Pita ( sir, spanać )", "Pita (sir, spanać)"),
        ("Розе - алк. 12,5% вол", "Розе"),
        ("Maj Vej alk 16% vol", "Maj Vej"),
        ("Alkoholni koktel", "Alkoholni koktel"),
        ("Heineken 0.0", "Heineken 0.0"),
        ("Lav (točeno) 0,3 l (točeno)", "Lav (točeno)"),
        ("Domaća lepinja - 100kom", "Domaća lepinja"),
        ("Sarmice - 3kom", "Sarmice - 3kom"),
        ("Garden (POSNI / VEGAN) 380 grama", "Garden"),
    ],
)
def test_clean(name: str, expected: str) -> None:
    assert clean(name) == expected


@pytest.mark.parametrize(
    ("heading", "expected"),
    [
        ("BELA VINA / WHITE WINE", "Bela vina"),
        ("DŽIN,TEKILA / GIN,TEQUILA", "Džin, tekila"),
        ("Supe i čorbe", "Supe i čorbe"),
        ("Vina 0,75 l", "Vina"),
        ("APERITIFS (0,03)", "Aperitifs"),
        ("RAKIJE \N{EN DASH} 0,03", "Rakije"),
    ],
)
def test_section_name(heading: str, expected: str) -> None:
    assert section_name(heading) == expected


def test_a_price_does_not_start_with_nought() -> None:
    assert price_in("Krompir 00 2") is None
    assert price_in("Krompir 040") is None
    assert price_in("Krompir 5.400") is not None
    assert price_in("Viski 0,03l..2600") is not None, "dots that lead to the price"
    assert price_in("Viski 0.2600") is None


@pytest.mark.parametrize("text", ["Gulaš 400g 1.100,00 rsd", "Gulaš 1.100,oo", "Gulaš 1.100,00mi"])
def test_a_price_can_end_in_hundredths(text: str) -> None:
    hit = price_in(text)

    assert hit is not None
    assert hit[1] == "1.100"


@pytest.mark.parametrize(
    ("text", "rest"), [("Supa 260,00 rsi", "Supa"), ("350 SIR NA ŽARU", "SIR NA ŽARU")]
)
def test_only_a_blurred_currency_goes_with_the_price(text: str, rest: str) -> None:
    assert without_price(text).strip() == rest
