"""Dish names and portion sizes: cleaning them up and matching them over time."""

import re
from hashlib import sha256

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
SIZE = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*"
    r"(grama|gr|g|гр|г|kg|кг|ml|мл|cl|l|л)"  # noqa: RUF001 - Cyrillic on purpose
    r"(?![^\W\d_])",
    re.IGNORECASE,
)

_LITRES = re.compile(r"(?<![\d.,])0[.,](?!0\b)\d{1,3}(?!\s*[%\d.,])")  # "Vinjak 0,03"

_PRICE = re.compile(
    r"(?<![\d,])(?<![^.]\.)([1-9]\d?[.,]?\d{2}0|[1-9]\d?0)(?:[.,][0oоOО]{2})?(?![\d%]|[.,]\d|\s?(?:gr?|гр|ml|мл)\b)",  # noqa: RUF001
    re.IGNORECASE,
)
# The same where prices need not end in 0, such as "989".
_ANY_PRICE = re.compile(
    r"(?<![\d.,])([1-9]\d?[.,]?\d{3}|[1-9]\d{1,2})(?![\d%]|[.,]\d|\s?(?:gr?|cm|ml|l)\b)",
    re.IGNORECASE,
)
_CURRENCY = re.compile(r"^\W*(?:(?:din|дин|[acdenoprs]{2,3}|[cnrs]{1,2}i)\b\.?)?", re.IGNORECASE)
_DINARS = re.compile(r"\s?(?:ди|[acdenoprs]{3}\b)", re.IGNORECASE)  # RSD in small print is a blur

_PICTURES = re.compile(
    r"[\u203c\u2190-\u2bff\ufe0f\u200d\U0001f000-\U0001faff\ue000-\uf8ff]"
)  # emoji, bullets


# Fingerprints of the names of what the project's owner does not want on the site.
_LEFT_OUT = frozenset(
    {
        "039d225a0bc58278",
        "0ec7230ac0446fc5",
        "12fb704aeeed0797",
        "25ec06cb9af5ec78",
        "27f0bbd98bcaa8cc",
        "30f97acfec539152",
        "4681eb5499ade9f1",
        "5ccf2c47a1f12cfc",
        "5d4c8fc20df2410a",
        "6fc56aff69c0c24f",
        "7af30378246782d3",
        "8aa1906bc82f8dc4",
        "9cfac3ecccb47aa1",
        "a55e73c6c6f39209",
        "aff87f637a2bd196",
        "f791f5d836906cae",
        "fb08eb9eff13fdce",
        "ffa77887a19a8be7",
    }
)


def key(name: str, *, numbers: bool = False) -> str:
    """Spell a name so that small differences between copies do not matter.

    Returns:
        Lowercase Latin words without accents, sizes or a translation after " / ". Numbers are
        left out unless `numbers` is set or they count pieces, years or guests.
    """
    text = re.sub(r"^\d+\.\s*", "", name.lower().translate(_SPELLING))
    text = SIZE.sub(" ", text).split(" / ", maxsplit=1)[0]
    word = r"[a-z]+|\d+" if numbers else r"[a-z]+|\d+(?=\)? kom| y\.o|yo\b| años| osob)"
    return " ".join(hit[0] for hit in re.finditer(word, text))


def fingerprint(name: str) -> str:
    """Turn a name into something that does not show it, however it is spaced.

    Returns:
        The start of its SHA-256.
    """
    return sha256(key(name).replace(" ", "").encode()).hexdigest()[:16]


def left_out(name: str) -> bool:
    """Tell whether something on a menu must not be on the site.

    Returns:
        True for those whose fingerprint is on the list.
    """
    return fingerprint(name) in _LEFT_OUT


def size_in(text: str) -> str | None:
    """Find the first portion size in a text.

    Returns:
        The size in grams or millilitres, such as "250 g", or None.
    """
    sizes = SIZE.finditer(text)
    hit = next((hit for hit in sizes if re.search(r"[1-9]", hit[1])), None)  # not "0,0 l"
    if hit is None:
        litres = _LITRES.search(text)
        return litres and f"{float(litres[0].replace(',', '.')) * 1000:g} ml"
    unit, factor = _UNITS[hit[2].lower()]
    amount = float(hit[1].replace(",", "."))
    if unit == "g" and amount < 1:
        factor = 1000  # "0,400 g" is a slip for kilograms
    if factor == 1000 and unit == "g" and amount >= 100:  # "300 kg" of tuna is one too
        factor = 1
    return f"{amount * factor:g} {unit}"


def price_in(text: str, *, odd: bool = False) -> re.Match[str] | None:
    """Find the price in a row of a picture. Only with `odd` can it end in another digit than 0.

    Returns:
        The last number that can be one, but rather one with its currency than one without.
    """
    hits = [*(_ANY_PRICE if odd else _PRICE).finditer(text)]
    marked = [hit for hit in hits if _DINARS.match(text, hit.end())]
    return next(reversed(marked or hits), None)


def without_price(text: str, *, odd: bool = False) -> str:
    """Take out the price that `price_in` finds, and its currency.

    Returns:
        The rest of the text.
    """
    hit = price_in(text, odd=odd)
    return f"{text[: hit.start()]} {_CURRENCY.sub(' ', text[hit.end() :])}" if hit else text


def without_sizes(text: str) -> str:
    """Take out the portion sizes.

    Returns:
        The rest of the text.
    """
    return _LITRES.sub(" ", SIZE.sub(" ", text))


def section_name(heading: str) -> str:
    """Turn a heading such as "BELA VINA / WHITE WINE" into the name of a section.

    Returns:
        The first language only, without capitals throughout: "Bela vina".
    """
    text = without_sizes(heading.split("/", maxsplit=1)[0])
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
    text = _LITRES.sub(" ", SIZE.sub(" ", text))
    text = re.sub(r"(\([^()]*\))\s*\1", r"\1", text)
    text = re.sub(r"\b\d{3,}\s*kom\b", "", text)  # a slip: nobody serves 100 flatbreads
    text = re.sub(r"(?<=\()\s+|\s+(?=\))", "", text)
    return " ".join(re.sub(r"\(\s*(?:circa\s*)?\)", " ", text).split()).strip(" .,-\u2013|")
