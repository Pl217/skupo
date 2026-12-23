import pytest

from skupo.names import clean, key, size_in


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Pljeskavica 250 g", "pljeskavica"),
        ("12. Čorba od  Ražnjića / Soup", "corba od raznjica"),
        ("Ћевапи са луком 0,3 kg", "cevapi sa lukom"),  # noqa: RUF001 - Cyrillic on purpose
        ("Đuveč, Њоке, Џигерица", "djuvec njoke dzigerica"),
        ("Ćevapi (10 kom)", "cevapi 10 kom"),
        ("Ćevapi (5 kom)", "cevapi 5 kom"),
    ],
)
def test_key_ignores_spelling_differences(name: str, expected: str) -> None:
    assert key(name) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Biftek 0.25 kg", "250 g"),
        ("Rakija 0,03 l", "30 ml"),
        ("Pivo 33cl", "330 ml"),
        ("Кобасице 310 г", "310 g"),  # noqa: RUF001 - Cyrillic on purpose
        ("Supa 300 ml, hleb 50 g", "300 ml"),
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
        ("Розе - алк. 12,5% вол", "Розе"),
        ("Maj Vej alk 16% vol", "Maj Vej"),
        ("Alkoholni koktel", "Alkoholni koktel"),
    ],
)
def test_clean(name: str, expected: str) -> None:
    assert clean(name) == expected
