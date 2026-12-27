import gzip
import json
import subprocess

import pytest

from skupo.model import Line
from skupo.text import edited_on, menu_lines, script_lines

_PAGE = """<html><head><style>p { color: red }</style></head><body>
<h2>Roštilj</h2><p>Ćevapi
  <b>10 kom</b></p></script><script>steal("cookies")</script><p> </p>450 rsd</body>"""
_LINES = [Line(text="Roštilj", heading=True), Line(text="Ćevapi 10 kom"), Line(text="450 rsd")]


def _pdf(content: bytes, trailer: bytes = b"") -> bytes:
    return b"\n".join(
        [
            b"%PDF-1.4",
            b"1 0 obj <</Type /Catalog /Pages 2 0 R>> endobj",
            b"2 0 obj <</Type /Pages /Kids [3 0 R] /Count 1>> endobj",
            b"3 0 obj <</Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Contents 4 0 R",
            b"/Resources <</Font <</F <</Type /Font /Subtype /Type1 /BaseFont /Courier>>>>>>>>",
            b"endobj",
            b"4 0 obj <</Length %d>> stream" % len(content),
            content,
            b"endstream endobj",
            b"trailer <</Root 1 0 R %s>>" % trailer,
            b"%%EOF",
        ]
    )


def test_a_page_gives_visible_lines_and_no_scripts() -> None:
    assert menu_lines(_PAGE.encode()) == _LINES


def test_a_compressed_page_is_unpacked() -> None:
    assert menu_lines(gzip.compress(_PAGE.encode())) == _LINES


def test_codes_of_a_menu_plugin_that_is_off_are_read_as_its_lines() -> None:
    page = """<p>[vc_custom_heading text=“Paste“ font=“x″][woodmart_menu_price
        description=“paradajz″ price=“620″ title=“Penne“][/vc_column] [woodmart_menu_price]</p>"""

    assert menu_lines(page.encode()) == [
        Line(text="Paste", heading=True),
        Line(text="Penne"),
        Line(text="620"),
        Line(text="paradajz"),
    ]


def test_a_price_does_not_run_into_the_number_before_it() -> None:
    page = b'<p><span>Vinjak 5</span><span class="item-price new">330 RSD</span></p>'

    assert menu_lines(page) == [Line(text="Vinjak 5 330 RSD")]


def test_the_title_of_a_tab_can_be_on_a_button() -> None:
    page = """<button data-tab="pice"><span>05</span> Piće</button><button>Meni</button>
        <div id="panel-pice"><div>Rosa</div></div><div id="panel-x">Niš</div>"""

    assert menu_lines(page.encode())[1:] == [
        Line(text="05 Piće", heading=True),
        Line(text="Rosa"),
        Line(text="Niš"),
    ]


def test_a_link_to_a_tab_goes_by_its_address_and_ends_with_the_link() -> None:
    page = """<a href="#panel-1" data-tab="x"><button>01</button> Piće</a>
        <div class="tab" id="panel-1">Rosa</div>"""

    assert menu_lines(page.encode())[1:] == [
        Line(text="01 Piće", heading=True),
        Line(text="Rosa"),
    ]


def test_the_title_of_a_tab_is_a_heading_above_what_it_holds() -> None:
    page = """<a href="#t1"><b>01.</b>Doručak</a><a data-w-tab="Tab 2">PIĆE</a>
        <a href="#t3">Mapa</a><a href="#t4"></a><div class="tab-content" id="t1">Omlet</div>
        <div class="w-tab-pane" data-w-tab="Tab 2">Kafa</div><div id="t3">Niš</div>
        <div class="tab" id="t4">Sok</div><p><a href="#">Korpa</a></p>
        <div class="tab">Čaj</div>"""

    lines = menu_lines(page.encode())

    assert [line.text for line in lines if line.heading] == ["01.Doručak", "PIĆE"]
    assert [line.text for line in lines][-8:] == [
        "01.Doručak",
        "Omlet",
        "PIĆE",
        "Kafa",
        "Niš",
        "Sok",
        "Korpa",
        "Čaj",
    ]


def test_a_menu_for_search_engines_is_read_without_the_dishes_that_have_no_price() -> None:
    dishes = [
        {"name": "Pasulj  400ml ", "description": "domaći", "offers": {"price": 565.0}},
        {"name": "Sutlijaš", "offers": None},
        {"name": "Gulaš", "offers": {"price": None}},
        {"name": "Čorba", "offers": {"price": 0}},
        {"name": "Burrito - KUPON", "offers": {"price": 740}},
        {"name": "Kesadilja obrok - nagr", "offers": {"price": 720}},
        {"name": "Limunana 0,33 - group nagrada", "offers": {"price": 220}},
        {"name": "Burrito Obrok Wolt", "offers": {"price": 1016}},
        {"name": "Burrito Glovo 20%", "offers": {"price": 736}},
        {"name": "Kesadilja 20%", "offers": {"price": 616}},
        {"name": "Tacos - FLAJER", "offers": {"price": 740}},
        {"name": "Kesadilja Obrok - FLAJE", "offers": {"price": 720}},
        {"name": "Somun", "offers": {"price": 95}},
    ]
    menu = {"hasMenuSection": [{"name": "NA KAŠIKU ", "hasMenuItem": dishes}, {"name": "KAFA"}]}
    data = json.dumps({"@type": "Restaurant", "hasMenu": menu})
    page = f'<p>Učitava se</p><script type="application/ld+json" id="menu-structured-data">{data}'

    assert menu_lines(f"{page}</script>".encode()) == [
        Line(text="NA KAŠIKU", heading=True),
        Line(text="Pasulj 400ml"),
        Line(text="565 RSD"),
        Line(text="Somun"),
        Line(text="95 RSD"),
        Line(text="KAFA", heading=True),
    ]


def test_the_menu_of_kfc_is_read_whole_from_its_data() -> None:
    dishes = [{"name": "Zinger", "offers": {"price": "650.00"}}]
    menu = {"hasMenuSection": [{"name": "BURGERI", "hasMenuItem": dishes}]}
    data = {"image": "https://a.example/kfc-web-ordering/logo.jpg", "hasMenu": menu}
    page = '<p>Prikaži više</p><script type="application/ld+json">'

    assert menu_lines(f"{page}{json.dumps(data)}</script>".encode()) == [
        Line(text="BURGERI", heading=True),
        Line(text="Zinger"),
        Line(text="650 RSD"),
    ]
    del data["image"]
    assert menu_lines(f"{page}{json.dumps(data)}</script>".encode()) == [Line(text="Prikaži više")]


def test_a_page_of_kfc_without_its_data_is_not_read_in_part() -> None:
    page = b'<link rel="canonical" href="https://kfc.rs/meni/dinein"><p>Zinger</p><p>650 RSD</p>'

    with pytest.raises(ValueError, match="KFC has no menu"):
        menu_lines(page)


@pytest.mark.parametrize("data", ["[]", "{}"])
def test_data_for_search_engines_without_a_menu_leaves_the_page_as_it_is(data: str) -> None:
    page = f'<p>Omlet</p><script id="menu-structured-data">{data}</script>'

    assert menu_lines(page.encode()) == [Line(text="Omlet")]


def test_a_menu_kept_as_data_is_shown_like_on_its_page() -> None:
    beers = {
        "sr": "PIVA",
        "items": [
            {"sr": "Moretti", "price": "360,00", "vol": "0,33 l"},
            {"sr": "Mohito", "price": "600,00"},
        ],
        "notes": [{"label": "Dodaci", "text": "limun", "price": "80"}],
    }
    data = json.dumps([{"title": "KARTA PIĆA", "secs": [beers, {"sr": "VINA"}]}])
    page = f"<h1>Meni</h1><script>\nconst DATA={data};\nconst app=1;</script>"

    assert menu_lines(page.encode()) == [
        Line(text="KARTA PIĆA", heading=True),
        Line(text="PIVA", heading=True),
        Line(text="Moretti"),
        Line(text="360,00 RSD 0,33 l"),
        Line(text="Mohito"),
        Line(text="600,00 RSD"),
        Line(text="Dodaci (limun)"),
        Line(text="80 RSD"),
        Line(text="VINA", heading=True),
    ]


def test_a_pdf_keeps_the_price_on_the_line_of_its_dish() -> None:
    text = b"BT /F 10 Tf 20 150 Td (Gulas) Tj 200 0 Td (650,00) Tj -200 -40 Td (Sarma) Tj ET"

    dish, second = menu_lines(_pdf(text))

    assert dish.text.split() == ["Gulas", "650,00"]
    assert second.text == "Sarma"


def test_a_pdf_can_have_letters_under_their_old_codes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "skupo.text._poppler", lambda *_: "D\x9eigerica\n\x8euti cvet\n\ufb01le\nKa\ufb00a"
    )

    lines = menu_lines(b"%PDF-1.4")

    assert [line.text for line in lines] == ["Džigerica", "Žuti cvet", "file", "Kaffa"]


def test_a_pdf_with_two_columns_is_read_column_by_column() -> None:
    text = b"BT /F 10 Tf 20 150 Td (Gulas) Tj 160 0 Td (Pivo) Tj -160 -40 Td (Sarma) Tj ET"

    lines = menu_lines(_pdf(text), [(0, 50), (50, 100)])

    assert [line.text for line in lines] == ["Gulas", "Sarma", "Pivo"]


def test_a_broken_pdf_is_an_error() -> None:
    with pytest.raises(subprocess.CalledProcessError):
        menu_lines(b"%PDF-1.4 nothing here")


def test_a_page_tells_the_day_it_was_edited_in_serbia() -> None:
    page = b'<meta property="article:modified_time" content="2026-12-14T23:30:00+00:00" />'

    assert edited_on(page) == "2026-12-15"
    assert edited_on(gzip.compress(page)) == "2026-12-15"
    assert edited_on(_PAGE.encode()) is None


def test_a_list_of_restaurants_tells_the_day_it_was_edited() -> None:
    page = 'Datum poslednjeg ažuriranja:\n <span class="right"><b>09.07.2026.</b></span>'

    assert edited_on(page.encode()) == "2026-07-09"


def test_a_pdf_tells_the_day_it_was_edited() -> None:
    assert edited_on(_pdf(b"", b"/Info <</ModDate (D:20251114125408+01'00')>>")) == "2025-11-14"
    assert edited_on(_pdf(b"")) is None


def _choice(label: str, *sizes: tuple[str, int | None]) -> dict[str, object]:
    additions = [{"label": size, "price_pokupisam": more} for size, more in sizes]
    return {"label": label, "additions": {"data": additions}}


def _product(name: str, price: int | None, *choices: dict[str, object]) -> dict[str, object]:
    return {
        "name": name,
        "category": {"name": "Pizze"},
        "price_pokupisam": price,
        "additions_categories": {"data": [*choices]},
    }


def test_a_web_shop_shows_its_prices_for_pickup() -> None:
    sizes = _choice(
        "Odabir Veličine",
        ("XL 42cm - Extra velika", 800),
        ("XL 42cm - Italiana", 800),
        ("M 27cm - Srednja", None),
    )
    products = [
        _product("Mexico", 490, _choice("Izaberi Rub", ("Rub punjen sirom", 220)), sizes),
        _product("Pomfrit", 190, _choice("Veličine", ("Mali", None), ("Veliki", 80))),
        _product("Samo za dostavu", None),
        {**_product("Jafoliza", 270), "category": {"name": "Sladoledi"}},
    ]
    shop = json.dumps(["$", "div", {"products": []}, {"children": [{"products": products}]}])
    stream = f'1:["price"]\n14e:{shop}\n2:null'
    page = "".join(
        f"<script>self.__next_f.push([1,{json.dumps(piece)}])</script>"
        for piece in (stream[:90], stream[90:])
    )

    assert menu_lines(f"<h1>Caribic</h1>{page}".encode()) == [
        Line(text="Pizze", heading=True),
        Line(text="Mexico 27 cm"),
        Line(text="490 RSD"),
        Line(text="Mexico 42 cm"),
        Line(text="1290 RSD"),
        Line(text="Pomfrit, mali"),
        Line(text="190 RSD"),
        Line(text="Pomfrit, veliki"),
        Line(text="270 RSD"),
        Line(text="Sladoledi", heading=True),
        Line(text="Jafoliza"),
        Line(text="270 RSD"),
    ]


def test_a_menu_in_a_script_is_read_from_one_text_to_another() -> None:
    script = (
        b'F=[{id:"wine",name:T("Vino"),emoji:"x",items:[{id:"red",name:T("Crno"),price:300}]}],'
        b'G=[{id:"soup",name:T("\\u010corbe","Soups"),emoji:"x",items:['
        b'{id:"fish",name:T("Riblja \\"ljuta\\"","Fish"),price:450,badge:T("P"),size:"300g"},'
        b'{id:"vege",name:T("Povrtna (posna)","Vegetable (vegan)"),priceLabel:T("Uskoro","Soon")},'
        b'{id:"day",name:T("Dana","Of the day (large)"),price:390}]},'
        b'{id:"gin",name:T("Gin"),emoji:"x"}]'
    )

    assert script_lines(script, '{id:"soup"', '{id:"gin"') == [
        Line(text="Čorbe", heading=True),
        Line(text='Riblja "ljuta"'),
        Line(text="450 RSD 300g"),
        Line(text="Dana"),
        Line(text="390 RSD"),
    ]
    for start, end in (('{id:"rum"', '{id:"gin"'), ('{id:"soup"', '{id:"rum"')):
        with pytest.raises(ValueError, match="the script has no part from"):
            script_lines(script, start, end)


def test_an_entry_of_a_script_that_is_written_in_another_way_is_not_skipped() -> None:
    script = b'[{id:"soup",name:T("Supa"),price:350},{id:"beef",name:"Goveda",price:390}]END'

    with pytest.raises(ValueError, match="only 1 of the 2 entries"):
        script_lines(script, '{id:"soup"', "END")
