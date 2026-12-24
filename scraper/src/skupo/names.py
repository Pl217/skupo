"""Dish names and portion sizes: cleaning them up and matching them over time."""

import re

_SPELLING = str.maketrans(
    {
        **dict(
            zip("абвгдежзијклмнопрстћуфхцчш", "abvgdezzijklmnoprstcufhccs", strict=True),
        ),
        **dict(zip("čćšžéèíâ", "ccszeeia", strict=True)),
        "ђ": "dj",
        "đ": "dj",
        "љ": "lj",
        "њ": "nj",
        "џ": "dz",
    }
)
_UNITS = {
    **dict.fromkeys(("g", "gr", "grama", "г", "гр"), ("g", 1)),  # noqa: RUF001 - Cyrillic on purpose
    **dict.fromkeys(("kg", "кг"), ("g", 1000)),
    **dict.fromkeys(("ml", "мл"), ("ml", 1)),
    "cl": ("ml", 10),
    **dict.fromkeys(("l", "л"), ("ml", 1000)),
}
_SIZE = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*"
    r"(grama|gr|g|гр|г|kg|кг|ml|мл|cl|l|л)"  # noqa: RUF001 - Cyrillic on purpose
    r"(?![^\W\d_])",
    re.IGNORECASE,
)

_LITRES = re.compile(r"(?<![\d.,])0[.,](?!0\b)\d{1,3}(?!\s*[%\d.,])")  # "Vinjak 0,03"

_PICTURES = re.compile(
    r"[\u203c\u2190-\u2bff\ufe0f\u200d\U0001f000-\U0001faff\ue000-\uf8ff]"
)  # emoji, bullets


def key(name: str, *, numbers: bool = False) -> str:
    """Spell a name so that small differences between copies do not matter.

    Returns:
        Lowercase Latin words without accents, sizes or a translation after " / ". Numbers are
        left out unless `numbers` is set or they count pieces, years or guests.
    """
    text = re.sub(r"^\d+\.\s*", "", name.lower().translate(_SPELLING))
    text = _SIZE.sub(" ", text).split(" / ", maxsplit=1)[0]
    word = r"[a-z]+|\d+" if numbers else r"[a-z]+|\d+(?=\)? kom| y\.o| años| osob)"
    return " ".join(hit[0] for hit in re.finditer(word, text))


def size_in(text: str) -> str | None:
    """Find the first portion size in a text.

    Returns:
        The size in grams or millilitres, such as "250 g", or None.
    """
    sizes = _SIZE.finditer(text)
    hit = next((hit for hit in sizes if re.search(r"[1-9]", hit[1])), None)  # not "0,0 l"
    if hit is None:
        litres = _LITRES.search(text)
        return litres and f"{float(litres[0].replace(',', '.')) * 1000:g} ml"
    unit, factor = _UNITS[hit[2].lower()]
    return f"{float(hit[1].replace(',', '.')) * factor:g} {unit}"


def section_name(heading: str) -> str:
    """Turn a heading such as "BELA VINA / WHITE WINE" into the name of a section.

    Returns:
        The first language only, without capitals throughout: "Bela vina".
    """
    text = _LITRES.sub(" ", _SIZE.sub(" ", heading.split("/", maxsplit=1)[0]))
    text = " ".join(re.sub(r"\(\s*\)", " ", text).replace(",", ", ").split()).strip(" -\u2013*")
    return text.capitalize() if text.isupper() else text


def clean(name: str) -> str:
    """Drop the number, translation, portion size, alcohol content and leftover dots.

    Returns:
        The name to show to visitors.
    """
    text = re.sub(r"\s*(?:\.{2,}|(?:- )?\b(?:alk|алк)\b).*$", "", name)
    text = _PICTURES.sub("", text)
    text = re.sub(r"^\d+\.\s+(?=\D)|Ø\s*\d+\s*cm", "", text)
    text = text.split(" / ", maxsplit=1)[0]
    text = re.sub(r"\([^)]*$", "", text)  # cut off by the site: "Dert (Kabernet..."
    text = _LITRES.sub(" ", _SIZE.sub(" ", text))
    text = re.sub(r"\b\d{3,}\s*kom\b", "", text)  # a slip: nobody serves 100 flatbreads
    text = re.sub(r"(?<=\()\s+|\s+(?=\))", "", text)
    return " ".join(re.sub(r"\(\s*(?:circa\s*)?\)", " ", text).split()).strip(" .,-\u2013|")
