from dataclasses import replace

import pytest

from skupo.history import (
    add_copy,
    connect,
    identify,
    maybe_renamed,
    mixed_up,
    name_in_full,
    problems,
    spell,
    swapped,
    use_new_names,
)
from skupo.model import Copy, Dish, Item, Kind, Menu, Names, Origin, PricePoint


def _menu(**prices: int) -> Menu:
    found = {name: Dish(name=name, price=price) for name, price in prices.items()}
    return add_copy(Menu(), found, date="2024-01-01", origin=Origin.ARCHIVE)


def test_identify_follows_portions_and_drops_what_it_cannot_tell_apart() -> None:
    soup = Dish(name="Čorba", price=250)
    small, large = (Dish(name="Riba", price=p, size=s) for p, s in ((700, "200 g"), (900, "1 kg")))
    dishes = [
        soup,
        Dish(name="corba", price=250),
        small,
        large,
        Dish(name="Tonno", price=800),
        Dish(name="Tonno", price=1200),
        Dish(name="***", price=100),
    ]

    assert identify(dishes) == {"corba": soup, "riba 200 g": small, "riba 1 kg": large}


def test_identify_tells_dishes_with_one_name_apart_by_section() -> None:
    chicken, turkey, steak = (
        Dish(name="Gorgonzola", price=1520, section="Piletina"),
        Dish(name="Gorgonzola", price=1900, section="Ćuretina"),
        Dish(name="Gorgonzola", price=3800, size="300 g"),
    )

    assert identify([chicken, turkey, steak]) == {
        "gorgonzola (piletina)": chicken,
        "gorgonzola (curetina)": turkey,
        "gorgonzola 300 g ()": steak,
    }


def test_identify_tells_names_apart_by_their_number() -> None:
    young, old, young_bottle, old_bottle = (
        Dish(name=f"Kraljica {age} - šljiva", price=price, size=size)
        for age, price, size in (
            (7, 390, "30 ml"),
            (14, 1150, "30 ml"),
            (7, 8700, "700 ml"),
            (14, 26000, "700 ml"),
        )
    )

    assert identify([young, young_bottle, old, old_bottle]) == {
        "kraljica 7 sljiva 30 ml": young,
        "kraljica 7 sljiva 700 ml": young_bottle,
        "kraljica 14 sljiva 30 ml": old,
        "kraljica 14 sljiva 700 ml": old_bottle,
    }


def test_identify_tells_brandies_apart_by_their_age_and_maker() -> None:
    dishes = [
        Dish(name=f"Šljiva {age}", price=price, size="30 ml", section=maker)
        for age, price, maker in ((5, 300, "Zekić"), (12, 550, "Zekić"), (12, 440, "Dukat"))
    ]

    assert identify(dishes) == dict(
        zip(
            ("sljiva 5 30 ml (zekic)", "sljiva 12 30 ml (zekic)", "sljiva 12 30 ml (dukat)"),
            dishes,
            strict=True,
        )
    )


def test_identify_keeps_the_order_of_the_menu() -> None:
    dishes = [
        Dish(name="Sir", price=300, size="100 g", section="Predjela"),
        Dish(name="Supa", price=250, section="Supe"),
        Dish(name="Sir", price=200, size="50 g", section="Prilozi"),
    ]

    assert list(identify(dishes)) == ["sir 100 g", "supa", "sir 50 g"]


def test_a_first_copy_and_a_normal_one_have_no_problems() -> None:
    assert problems(Menu(), {"a": Dish(name="a", price=100)}) == []
    assert problems(_menu(a=100), {"a": Dish(name="a", price=120)}) == []


def test_problems_of_a_misread_copy() -> None:
    menu = _menu(a=100, b=100, c=100)

    assert problems(menu, {}) == ["no prices found"]
    assert problems(menu, {"x": Dish(name="x", price=100)}) == ["only 0 of 3 known dishes found"]
    assert problems(menu, {name: Dish(name=name, price=1000) for name in "abc"}) == [
        "typical price changed +900%",
        "a: 100 -> 1000",
        "b: 100 -> 1000",
        "c: 100 -> 1000",
    ]


def test_dishes_with_one_name_can_be_mixed_up_after_a_change_in_the_menu() -> None:
    def read(*prices: int) -> list[Dish]:
        return [Dish(name="Fokača", price=price, section="Pice") for price in prices]

    names: Names = {"Pice": {"fokaca": ("Fokača", "Fokača sa sirom"), "mala": "Mala pica"}}
    found = identify(name_in_full(read(260, 380), names))
    menu = add_copy(Menu(), found, date="2025-01-01", origin=Origin.ARCHIVE)

    assert mixed_up(menu, read(260, 380), names) == []
    assert mixed_up(menu, read(280, 400), names) == []
    assert mixed_up(menu, [], names) == []
    assert mixed_up(Menu(), read(380), names) == []
    assert mixed_up(menu, read(380), names) == ["fokaca: stands for 2 dishes, but the menu has 1"]
    assert mixed_up(menu, read(380, 260), names) == [
        "fokaca: the dishes with this name may be in another order"
    ]


def test_add_copy_notes_changes_new_dishes_and_missing_ones() -> None:
    first = {
        "gulas": Dish(name="Gulas", price=500, size="300 g"),
        "sarma": Dish(name="Sarma", price=400),
        "riba": Dish(name="Riba", price=900),
        "sir": Dish(name="Sir", price=760, size="200 g"),
        "merlo": Dish(name="Merlo", price=350),
    }
    second = {
        "gulas": Dish(name="Gulaš", price=650),
        "sarma": Dish(name="Sarma", price=400),
        "sir": Dish(name="Sir", price=240, size="50 g"),
        "merlo": Dish(name="Merlo", price=2100, size="750 ml"),
        "loza": Dish(name="Loza", price=200, kind=Kind.DRINK),
    }
    menu = add_copy(Menu(), first, date="2024-01-01", origin=Origin.ARCHIVE)
    menu = add_copy(menu, second, date="2025-01-01", origin=Origin.ARCHIVE)
    menu = add_copy(menu, second, date="2025-02-02", origin=Origin.SITE)

    assert menu.copies == (
        Copy(date="2024-01-01", origin=Origin.ARCHIVE),
        Copy(date="2025-01-01", origin=Origin.ARCHIVE, last_seen="2025-02-02"),
    )
    old, new = "2024-01-01", "2025-01-01"
    assert menu.items == (
        Item(
            id="gulas",
            name="Gulaš",
            kind=Kind.FOOD,
            history=(
                PricePoint(date=old, price=500, size="300 g"),
                PricePoint(date=new, price=650, size="300 g"),
            ),
        ),
        Item(
            id="sarma",
            name="Sarma",
            kind=Kind.FOOD,
            history=(PricePoint(date=old, price=400),),
        ),
        Item(
            id="sir",
            name="Sir",
            kind=Kind.FOOD,
            history=(PricePoint(date=new, price=240, size="50 g"),),
        ),
        Item(
            id="merlo",
            name="Merlo",
            kind=Kind.FOOD,
            history=(PricePoint(date=new, price=2100, size="750 ml"),),
        ),
        Item(
            id="loza",
            name="Loza",
            kind=Kind.DRINK,
            history=(PricePoint(date=new, price=200),),
        ),
        Item(
            id="riba",
            name="Riba",
            kind=Kind.FOOD,
            gone=new,
            history=(PricePoint(date=old, price=900),),
        ),
    )


def test_a_second_copy_on_the_same_day_replaces_the_first() -> None:
    found = {"a": Dish(name="a", price=110)}

    menu = add_copy(_menu(a=100), found, date="2024-01-01", origin=Origin.SITE)

    assert menu.copies == (Copy(date="2024-01-01", origin=Origin.SITE),)
    assert menu.items[0].history == (PricePoint(date="2024-01-01", price=110),)


def test_older_names_lead_to_the_new_one_unless_a_copy_has_both() -> None:
    old, new, other = (Dish(name=name, price=100) for name in ("Pica", "Bela pica", "Supa"))
    renamed = {"pica": "bela pica", "bela pizza": "bela pica"}

    assert use_new_names({"pica": old, "supa": other}, renamed) == {"bela pica": old, "supa": other}
    assert use_new_names({"pica": old, "bela pica": new}, renamed) == {
        "pica": old,
        "bela pica": new,
    }
    assert use_new_names({"pica": old, "bela pizza": new}, renamed) == {
        "bela pica": old,
        "bela pizza": new,
    }


def _copies(*copies: dict[str, int]) -> Menu:
    menu = Menu()
    for month, prices in enumerate(copies, start=1):
        found = {name: Dish(name=name.title(), price=price) for name, price in prices.items()}
        menu = add_copy(menu, found, date=f"2024-0{month}-01", origin=Origin.SITE)
    return menu


def test_connect_joins_the_histories_of_a_renamed_dish() -> None:
    menu = _copies({"pavlaka": 200, "supa": 90}, {"kisela pavlaka": 200}, {"kisela pavlaka": 250})

    joined = connect(menu, {"pavlaka": "kisela pavlaka", "never seen": "supa"})

    assert {item.id: item for item in joined.items} == {
        "supa": menu.items[-1],
        "kisela pavlaka": Item(
            id="kisela pavlaka",
            name="Kisela Pavlaka",
            kind=Kind.FOOD,
            history=(
                PricePoint(date="2024-01-01", price=200),
                PricePoint(date="2024-03-01", price=250),
            ),
        ),
    }


def test_connect_keeps_that_the_renamed_dish_is_gone_too() -> None:
    menu = _copies({"a": 200}, {"b": 210}, {"c": 100})

    assert {item.id: item.gone for item in connect(menu, {"a": "b"}).items} == {
        "b": "2024-03-01",
        "c": None,
    }


def test_connect_renames_a_dish_that_was_not_seen_under_its_new_name_yet() -> None:
    menu = connect(_copies({"a": 200}), {"a": "b"})

    assert [item.id for item in menu.items] == ["b"]
    assert problems(menu, {"b": Dish(name="B", price=210)}) == []


@pytest.mark.parametrize(
    "copies",
    [
        ({"a": 200, "b": 300},),
        ({"a": 200, "b": 300}, {"b": 300}),
    ],
)
def test_connect_leaves_dishes_apart_that_were_on_the_menu_together(
    copies: tuple[dict[str, int], ...],
) -> None:
    menu = _copies(*copies)

    assert connect(menu, {"a": "b"}) == menu


def test_similar_names_that_replace_each_other_are_reported() -> None:
    before = {"pasta con funghi": 100, "bologneze": 100, "sarma": 100, "biftek bordo": 100}
    after = {"con funghi": 100, "bolognese": 100, "biftek u bordo sosu": 100, "riba": 100}

    assert maybe_renamed(_copies(before)) == []
    assert maybe_renamed(_copies(before, after)) == [
        ("pasta con funghi", "con funghi"),
        ("bologneze", "bolognese"),
        ("biftek bordo", "biftek u bordo sosu"),
    ]
    assert maybe_renamed(_copies(before, after, after)) == []


def test_similar_names_in_different_sections_are_not_reported() -> None:
    old = {"biftek": Dish(name="Biftek", price=100, section="Biftek")}
    new = {"biftek salata": Dish(name="Biftek salata", price=100, section="Salate")}
    menu = add_copy(Menu(), old, date="2024-01-01", origin=Origin.SITE)

    assert maybe_renamed(add_copy(menu, new, date="2024-02-01", origin=Origin.SITE)) == []


@pytest.mark.parametrize(
    ("edited", "kept"),
    [
        ("2024-06-05", "2024-06-05"),
        ("2025-01-01", "2025-01-01"),
        ("2024-01-01", None),  # the prices changed later than the menu says
        ("2025-01-02", None),
        (None, None),
    ],
)
def test_the_day_of_editing_must_fall_between_the_copies(
    edited: str | None, kept: str | None
) -> None:
    found = {"a": Dish(name="a", price=110)}

    menu = add_copy(_menu(a=100), found, date="2025-01-01", origin=Origin.SITE, edited=edited)

    assert menu.copies[-1].edited == kept


def test_the_first_copy_can_be_older_than_the_day_it_was_saved() -> None:
    menu = add_copy(Menu(), {}, date="2024-01-01", origin=Origin.SITE, edited="2022-05-05")

    assert menu.copies[0].edited == "2022-05-05"


def test_copies_without_a_change_only_move_the_day_the_menu_was_last_seen() -> None:
    menu = _copies({"a": 100}, {"a": 100}, {"a": 100}, {"a": 120}, {"a": 120, "b": 50}, {"b": 50})

    assert [(copy.date, copy.last_seen) for copy in menu.copies] == [
        ("2024-01-01", "2024-03-01"),
        ("2024-04-01", None),
        ("2024-05-01", None),
        ("2024-06-01", None),
    ]


def test_a_change_was_after_the_last_copy_that_did_not_show_it() -> None:
    menu = _copies({"a": 100}, {"a": 100})
    found = {"a": Dish(name="a", price=110)}

    for edited, kept in (("2024-01-15", None), ("2024-02-15", "2024-02-15")):
        later = add_copy(menu, found, date="2024-03-01", origin=Origin.SITE, edited=edited)
        assert later.copies[-1].edited == kept
    with pytest.raises(ValueError, match="2024-01-15 is older than the last copy, 2024-02-01"):
        add_copy(menu, found, date="2024-01-15", origin=Origin.SITE)


def test_older_copies_are_refused() -> None:
    with pytest.raises(ValueError, match="2023-01-01 is older than the last copy, 2024-01-01"):
        add_copy(_menu(a=100), {}, date="2023-01-01", origin=Origin.ARCHIVE)


def test_sections_are_kept_and_a_copy_without_them_is_suspicious() -> None:
    def dish(section: str | None) -> dict[str, Dish]:
        return {"a": Dish(name="a", price=100, section=section)}

    menu = add_copy(Menu(), dish("Supe"), date="2024-01-01", origin=Origin.SITE)
    assert problems(menu, dish(None)) == ["only 0 of 1 known sections found"]

    menu = add_copy(menu, dish("Predjela"), date="2025-01-01", origin=Origin.SITE)
    assert menu.items[0].section == "Predjela"
    assert menu.items[0].history == (PricePoint(date="2024-01-01", price=100),)


def test_misread_names_are_corrected_by_what_is_known() -> None:
    def read(*names: str) -> list[Dish]:
        return [Dish(name=name, price=500, section="Supe") for name in names]

    menu = add_copy(
        Menu(), identify(read("Teleća čorba", "Pileća supa")), date="2024-01-01", origin=Origin.SITE
    )
    menu = add_copy(menu, identify(read("Teleća čorba")), date="2025-01-01", origin=Origin.SITE)
    names = {"Supe": {"kba": "Riblja čorba"}}

    def spelled(*names_read: str) -> list[str]:
        return [dish.name for dish in spell(read(*names_read), menu, names)[0]]

    # A dish that is gone is no longer looked for, and one name is not given twice.
    assert spelled("Teleca čopba", "KBA", "Pileća sупа") == [  # noqa: RUF001
        "Teleća čorba",
        "Riblja čorba",
        "Pileća sупа",  # noqa: RUF001
    ]
    assert spelled("Teleća čorba", "Teleća čorba 2x") == ["Teleća čorba", "Teleća čorba 2x"]
    assert spelled("Teleća čorba", "Jareća čorba") == ["Teleća čorba", "Jareća čorba"]
    assert spell([Dish(name="Teleca čopba", price=500)], menu, names)[0][0].name == "Teleca čopba"


def test_a_guessed_name_is_given_once_and_doubted_when_the_price_differs() -> None:
    def read(**prices: int) -> list[Dish]:
        return [Dish(name=name, price=price) for name, price in prices.items()]

    menu = _menu(pilecacorba=400)

    assert spell(read(pilecacorda=400), menu, {}) == (read(pilecacorba=400), [])
    assert spell(read(telecacorba=480), menu, {}) == (
        read(pilecacorba=480),
        ["telecacorba 480 may not be pilecacorba"],
    )
    assert spell(read(pilecacorda=400, pilecacorka=500), menu, {}) == (
        read(pilecacorba=400, pilecacorka=500),
        [],
    )
    glasses = read(pilecacorda=400) * 2
    assert spell(glasses, menu, {}) == (read(pilecacorba=400) * 2, [])
    assert spell(read(corda=400), menu, {"": {"corba": "Čorba"}})[1] == []


def test_a_new_dish_for_the_price_of_a_missing_one_may_be_misread() -> None:
    menu = _menu(gulas=500, sarma=620, supa=250)
    found = {
        name: Dish(name=name, price=price)
        for name, price in (("gulas", 500), ("komo", 620), ("corba", 300))
    }

    assert swapped(menu, found) == ["komo 620 may be sarma"]
    assert swapped(add_copy(menu, found, date="2024-02-01", origin=Origin.SITE), found) == []


def test_names_that_lean_on_the_title_of_their_section_are_completed() -> None:
    read = [
        Dish(name="Mala", price=500, size="200 g", section="Pljeskavice"),
        Dish(name="Punjeni ćevap", price=1500, section="Pljeskavice"),
        Dish(name="Mala", price=300, section="Pice"),
        Dish(name="Mala", price=200),
    ]

    named = name_in_full(read, {"Pljeskavice": {"mala": "Mala pljeskavica"}})

    assert [dish.name for dish in named] == ["Mala pljeskavica", "Punjeni ćevap", "Mala", "Mala"]
    assert named[0].size == "200 g"


def test_dishes_with_the_same_name_can_be_named_in_the_order_of_the_menu() -> None:
    names: Names = {"Voda": {"rosa": ("Rosa 1 l", "Rosa mala"), "heba": "Heba gazirana"}}
    rosa = [Dish(name="ROSA", price=price, section="Voda") for price in (240, 150)]
    heba = Dish(name="Heba", price=200, section="Voda")
    named = [
        Dish(name="Rosa", price=240, size="1000 ml", section="Voda"),
        Dish(name="Heba gazirana", price=200, section="Voda"),
        Dish(name="Rosa mala", price=150, section="Voda"),
    ]

    assert name_in_full([rosa[0], heba, rosa[1]], names) == named
    assert spell([rosa[0], heba, rosa[1]], Menu(), names) == (named, [])

    # With another number of them, nobody knows which is which.
    assert name_in_full(rosa[:1], names) == rosa[:1]
    assert spell([*rosa, *rosa], Menu(), names) == ([*rosa, *rosa], [])


def test_dishes_from_a_photo_stay_until_the_menu_itself_has_them() -> None:
    menu = _menu(gulas=500, baklava=280, tulumba=200, krempita=250)
    photo = "2024-03-03"
    menu = replace(
        menu,
        items=(menu.items[0], *(replace(item, photo=photo) for item in menu.items[1:])),
    )
    found = {"gulas": Dish(name="Gulaš", price=500), "supa": Dish(name="Supa", price=280)}

    assert problems(menu, found) == [], "only one dish is expected"
    assert swapped(menu, found) == []
    later = add_copy(menu, found, date="2024-04-01", origin=Origin.SITE)
    assert {item.id: (item.gone, item.photo) for item in later.items} == {
        "gulas": (None, None),
        "supa": (None, None),
        "baklava": (None, photo),
        "tulumba": (None, photo),
        "krempita": (None, photo),
    }

    found["baklava"] = Dish(name="Baklava", price=300)
    later = add_copy(later, found, date="2024-05-01", origin=Origin.SITE)
    baklava = next(item for item in later.items if item.id == "baklava")
    assert (baklava.photo, [point.price for point in baklava.history]) == (None, [280, 300])
    del found["baklava"]
    later = add_copy(later, found, date="2024-06-01", origin=Origin.SITE)
    assert {item.id: item.gone for item in later.items}["baklava"] == "2024-06-01"


def test_connect_keeps_that_a_renamed_dish_comes_from_a_photo() -> None:
    old = Item(
        id="a",
        name="A",
        kind=Kind.FOOD,
        gone="2024-02-01",
        history=(PricePoint(date="2024-01-01", price=100),),
    )
    new = Item(
        id="b",
        name="B",
        kind=Kind.FOOD,
        photo="2024-02-01",
        history=(PricePoint(date="2024-02-01", price=110),),
    )

    (item,) = connect(Menu(items=(old, new)), {"a": "b"}).items
    assert (item.gone, item.photo, len(item.history)) == (None, "2024-02-01", 2)


def test_connect_joins_a_dish_from_a_photo_with_its_name_on_the_menu() -> None:
    old, new = (
        Item(id=id_, name=id_, kind=Kind.FOOD, photo=photo, history=(point,))
        for id_, photo, point in (
            ("a", "2024-01-01", PricePoint(date="2024-01-01", price=100)),
            ("b", None, PricePoint(date="2024-02-01", price=110)),
        )
    )

    (item,) = connect(Menu(items=(old, new)), {"a": "b"}).items
    assert (item.id, item.gone, item.photo, len(item.history)) == ("b", None, None, 2)
