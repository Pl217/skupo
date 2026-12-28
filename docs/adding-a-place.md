# Adding a place

A place is one entry in [data/places.json](../data/places.json). Most need no new code, only the
right settings.

## Steps

1. Look the place up in [places.md](places.md): it may have been left out for a reason.
2. Choose the menu as [sources.md](sources.md) says, and make sure it has dine-in prices.
   A menu from a helper site has to be [compared with delivery services](sources.md#comparing-with-a-delivery-service).
3. Add the entry with the [basic settings](#basic-settings) and the [reader](#readers) that fits.
4. Try the settings. This saves nothing, so repeat it until the result is right. Compare every dish,
   price, portion and section with the menu, and what is food or drink. Then look at the
   [warnings](#what-try-warns-about) at the end:

   ```bash
   docker compose run --rm tools-py python -m skupo try <place>
   ```

   To spare the website, save the menu's pages or files in `research/` once and add them to the
   command, such as `../research/menu.html`.
5. Add older copies if there are any, see [below](#older-copies).
6. Save today's menu:

   ```bash
   docker compose run --rm tools-py python -m skupo check <place>
   ```

7. Look at the place on the website (`README.md` has the command).
8. Move its row in [places.md](places.md) to "On the site". A test fails if it is missing there.

## What `try` warns about

| Warning | What to do |
| --- | --- |
| Lines with a price that no dish has | Look for dishes that the reader misses. Phone numbers, years, offers and delivery fees are listed too, and are fine |
| Left out | Dishes under 50 dinars, and those with the same name and portion as another one in their section. If they are real, use `lowest_price` or a list in `names`, see [below](#other-settings) |
| Saved once, although several sections have it | If they are two dishes, such as the quince brandies of two distilleries, name them apart with `names`. A dish that the menu simply repeats is fine |
| Settings that do nothing here | Look for misspelled ones. Some are only needed for older copies |
| Looks wrong | `check` would hold the menu back for this |

## Basic settings

| Setting | Needed | Meaning |
| --- | --- | --- |
| `slug` | Always | The name in links and file names |
| `name`, `address` | Always | What visitors see |
| `url` | Unless it has `photos` | The menu's https address |
| `reader` | Unless it has `photos` | The [layout](#readers) of the menu |
| `photos` | Today's menu is known only from photos | `true`. The weekly check leaves the place out, and visitors see the date of the photo. No setting but `slug`, `name`, `address`, `receipt` and `partial` goes with it, see [below](#a-place-known-only-from-photos) |
| `receipt` | The photos show receipts, not a menu | `true`, together with `photos`. Visitors see that this is not the whole menu |
| `partial` | The photos show only some pages of the menu | `true`, together with `photos`. Visitors see that this is only a part |
| `source` | Not on the restaurant's own site | The name of the site that has the menu, such as `niskimeni.rs`. Visitors see it with the date of the menu |
| `refuses_github` | The site shows its menu on your computer, but not to GitHub | `true`. The weekly check leaves the place out, see [maintenance.md](maintenance.md#sites-that-refuse-github) |
| `owner_agreed` | The owner of such a site allowed the scraper in writing | `true`, together with `refuses_github`. The workflow `update-agreed` then reads the menu through Scrape.do. Only for a menu on a single page: `links`, `more_pages` and `script_part` do not work there |

## Finding the menu

| Setting | Use it when | Meaning |
| --- | --- | --- |
| `more_pages` | The menu has several pages | The other addresses, read after `url` |
| `page_titles` | Those pages do not say what they list | A title for each page, `url` first. It works like a heading above the page |
| `links` | The addresses of the files change, such as a PDF with the year in its name | A list with a part of each address that stays the same. `url` is then the page that links to them |
| `links_host` | Those files are on another site | The name of that site, such as `files.example` |
| `script_part` | The page shows its dishes only with scripts, and one of its own scripts has them as text, such as `{id:"soup",name:T("Čorbe"),…`. Only for sites made with Next.js | The text that the menu starts with, and the one right after its end. The scraper opens the page's scripts until one has the first text, and reads that part. It never runs them. `links`, `more_pages` and `page_titles` do nothing together with it |
| `shown_at` | `url` is a file that nobody would want to open | The page for visitors |

## Sections and drinks

Lines are written the way the scraper compares them: lowercase, Latin, without accents and without a
translation after " / ". "HLEB / BREAD" is `hleb`.

| Setting | Use it when | Meaning |
| --- | --- | --- |
| `drinks_start_at` | The menu has drinks | The lines where it switches to drinks |
| `food_starts_at` | Food comes after drinks | The lines where it switches to food. A menu starts with food, unless only this setting is given |
| `ends_at` | The page repeats the menu, or has an old one, further down | The line where that starts |
| `sections` | The headings alone do not show the sections | The lines that open one, and the name to show. When the page lists the titles only above the whole menu, such as on tabs, use the first dish of each section |
| `plain_titles` | The titles in `sections`, or the lines where drinks or food start, are ordinary lines, not headings | `true` |
| `columns` | A PDF has columns side by side with their own sections | Where each starts and ends in percent of the page, such as `[[0, 50], [50, 100]]` |

## Other settings

| Setting | Use it when | Meaning |
| --- | --- | --- |
| `names` | A name makes no sense without its section, such as `Mala` below `Pljeskavice` | By section: the name as the menu has it, in the spelling above, and the full one |
| `names` with a list | Dishes have the same name, such as `Fokača` with three toppings | The names in the order of the menu, such as `"fokaca": ["Fokača", "Fokača sa parmezanom"]`. When the menu has another number of them or another order, it is held back until you correct the list. A portion can be part of the name: `Voda 0,33 l` |
| `lowest_price` | The menu has real prices under 50 dinars, such as for a sauce | The lowest one. Look at every price under 50 first |
| `pickup_discount` | The place has no dine-in, and its menu gives a discount for pickup | The percentage, such as `20`. The saved prices are lower by that much. When the menu no longer mentions it, it is held back |
| `mistakes` | A section of the menu is clearly wrong, such as salads at the price of an extra | By section, as visitors see it: `prices` leaves the section out, `portions` leaves out only its portions. Say why in [places.md](places.md) |
| `renamed` | The restaurant renamed a dish | The `id` of the old name and of the new one, from `data/menus/`. After a second renaming, both old names lead to the newest |
| `dated` | The menu says truthfully when it was edited | `true`: price changes get that date. Compare two saved copies first |
| `script`, `areas` | The menu is a picture | See [below](#menus-that-are-pictures) |

To keep something off the site at every place, add the fingerprint of its name to `_LEFT_OUT` in
[names.py](../scraper/src/skupo/names.py). The next check also removes its older prices. Each spelling
needs its own, but capitals, accents and spaces do not matter. This prints one:

```sh
docker compose run --rm tools-py python -c "from skupo.names import fingerprint; print(fingerprint('Lepinja'))"
```

## Readers

The groups show where each layout was found. A reader works for any menu with lines like these. `↵`
starts a new line, and bold text is a heading.

### Web pages

| `reader` | What the menu looks like |
| --- | --- |
| `price_below` | `Lepinja` ↵ a line with the price. Also for the web shop of Caribic, whose prices for pickup and sizes come from the data in the page, and for a menu found with `script_part`. Also for app.emeni.rs, where the dishes come from the data in the page and those without a price, coupons, rewards, and offers for Glovo and Wolt are left out. And for KFC, whose page shows only nine dishes per section, but has all of them in its data. A name that ends in "20%" or "25%" is taken for an offer, so look for real dishes with such a name |
| `price_on_its_own` | `Lepinja` ↵ `480 RSD` or `480din`, or only `480` above the dish |
| `name_then_price` | `Lepinja` ↵ description ↵ `1.190`, or `260 / 5.800` for two sizes |
| `price_columns` | A table with `Pizza Sastojci M L XL` above it: `Lepinja` ↵ what is in it ↵ `300 RSD` ↵ `490 RSD` ↵ `—`, or one price below `Cena`. When `Cena` and sizes stand together, only `Cena` is read |
| `price_after_size` | `Lepinja 250g410 RSD`, or **Burger** ↵ `Double2×70 g710 RSD` for each size |
| `price_and_sale` | `Lepinja 320 RSD 290 RSD`, where the second price is for a sale and does not count, or `Kobasica 150gr / 300gr 420 RSD / 760 RSD`. A beer can be a heading: **Pivo** ↵ **360 rsd / 450 rsd** for a small and a large one, or **0.33l / 560 RSD** |
| `slash_sizes` | `Lepinja` ↵ `610`, or `610 / 910 / 1500` for three sizes |
| `price_between` | `Lepinja` ↵ `1.480` ↵ `250g` |
| `price_glued` | `Lepinja` ↵ `500 g1.600 RSD` |
| `after_dash` | `Lepinja - 120 din.` |
| `glued_at_end` | `LEPINJA / FLATBREAD 200g80,00` |
| `one_line` | `Lepinja, 120 din`, `Lepinja120 rsd / 200g`, `Lepinja120 rsd/kg`, or `Lepinja ... 500g /250g 200/120 din` for two portions, or `Preliv mali/srednji/veliki 50/60/70 din` |
| `last_number` | `Lepinja 200g 120` |
| `with_code` | `703 Riba 880 RSD` |
| `letter_sizes` | Pizzas in M, L and XL |
| `named_sizes` | `Mala 26 · Srednja 36 · Porodična 46710 – 860 – 1350` |

### Web pages with the dish as a heading

| `reader` | What the menu looks like |
| --- | --- |
| `under_heading` | **Pivo** ↵ `0,3l 340,00` |
| `price_above` | `580 RSD`, or `580 rsd / kg` ↵ **Lepinja** |
| `labelled_price` | **Lepinja** ↵ `200g` ↵ `Price1,000.00 RSD`, or `Cena: 180 RSD 100g` |
| `by_diameter` | `1` ↵ **Kapričoza** ↵ `33` ↵ `cm` ↵ `840 din`, for each size |
| `portion_headings` | **Lepinja** ↵ `400.00дин` ↵ **300g**, or **150g295.00дин** for each portion |
| `prices_in_headings` | **Lepinja** ↵ **350g / 450g** ↵ **480 RSD / 680 RSD**, or a name with a choice, such as **Pomfrit (mali / veliki)** |
| `price_in_heading` | **Lepinja** ↵ **560,00 din.**, maybe with a heading for each size |
| `heading_or_line` | **Lepinja**, or an ordinary line ↵ `1130` |
| `whole_and_half` | **Lepinja** ↵ `410 RSD`, or `280 RSD – 380 RSD` for half and a whole portion |
| `standard_and_family` | **Kapričoza** ↵ `950 din 1.800 din` |
| `variants` | **Lepinja** ↵ `650 DIN`, or a price for each kind of meat |
| `portions_below` | **Ćevapi** ↵ `550/950` ↵ `200gr/400gr` |
| `sizes_in_heading` | **Krilca 300/500g** ↵ `350 / 650 rsd` |
| `category_below` | **Tuna 350/550g** ↵ `690/840 din` ↵ its section |
| `category_and_price` | **Lepinja** ↵ `Hleb 1.090,00 рсд`, with its categories before the price, or `390 din. Dodaj u korpu`. Of two prices, the first counts: the other is for a sale |

### PDFs

| `reader` | What the menu looks like |
| --- | --- |
| `price_at_end` | `Lepinja ... 120,00`, also with a portion and a currency: `Lepinja   200 g   130,00 RSD` |
| `columns` | `LEPINJA   200 g   120rsd` |
| `weight_then_price` | `Lepinja     250g`, with the price on one of the next lines |
| `portions_in_row` | `Ćevapi   200/300g   430/650 din` |
| `dinars_in_row` | `Качамак 500гр___490 дин.`, or `Лоза (0,03 l) 170 дин. (0,05 l) 200 дин.` |
| `dots_between` | `Lepinja . . . . 200gr . . . . 120.00`, or `Lepinja......200g......120 din.` |
| `side_by_side` | `Lepinja 200g   120`, or `Lepinja - 200g/400g   120/200`, without a currency. A row can have two dishes |
| `spaced_digits` | `Lepinja   1 2 0 , 00` |
| `name_and_translation` | The dish, its translation, and `400 din.` below or to the right of that |
| `price_over_name` | `350 RSD` ↵ `Lepinja 250g`. What is in it can stand right of the price, and then the name is in capitals |
| `with_allergens` | `PASULJ A, L   625, 00`, with letters for allergens. A row can have two dishes, and a dish two prices, `725,00 / 945,00`, for the portions in its name or a small and a large one |
| `piece_and_whole` | `1. LEPINJA ... 1/4 170 din 1/1 850 din`, for a piece and a whole one. The prices can also stand before or after the names. When a section has more or fewer prices than names, the menu is held back |

### Pictures

| `reader` | What the menu looks like |
| --- | --- |
| `from_picture` | A photo, a scan, or a PDF made of them |

If none fits, write a new one in `scraper/src/skupo/readers.py`, with tests, and add it here.

## Menus that are pictures

The scraper reads a picture with Tesseract five times, at different sizes, and takes the price that
most readings agree on. It holds the menu back when:

- the readings do not agree, or a price does not end in 0 where it should;
- a name is only nearly one that is known and has another price: that can be another dish;
- a dish is missing and a new one in the same section has the same price: that can be one dish
  whose name was misread.

| Setting | Meaning |
| --- | --- |
| `script` | `cyrillic` or `latin`: how the menu is written |
| `areas` | The parts to read, in the order of the menu. Leave out drawings and headings |
| `names` | Corrects names that are misread or take two rows, by section: the name as it is read and the right one. A name that is nearly one of these, or one already in the menu, is corrected by itself |

Compare every price with the picture before the first commit.

### Areas

Each of the `areas` has:

| Field | Meaning |
| --- | --- |
| `page` | The page, counted through all files. A page over five times as high as wide counts as several: each part is 1.5 times as high as wide |
| `title` | The section |
| `columns`, `rows` | Pairs of where they start and end, in percent of the page. On a very long page, `rows` can go on in the next part, up to 200 |
| `one_dish` | `true` for a part with a single dish. Its name can take several rows, and a second, lower price is a small portion |
| `dotted` | `true` for rows of dots between the dish and its price, which are read as words |
| `odd_prices` | `true` when prices can end in another digit than 0, such as `989`. Then a misread last digit is not noticed, so use it only where it is needed |
| `large` | `true` when the letters are large, about 2% of the height of the page. They are read better when shown smaller |
| `sizes` | `false` to ignore portions that are printed too small to read |

## Prices from a photo

A photo of a printed menu is not read by the scraper. A person takes the prices from it and enters
them in the place's file in `data/menus/`:

1. Compare every dish in the photo with the saved menu. For a dish that both have, the menu that the
   weekly check reads counts; a portion that it does not mention can come from the photo. When a price
   is different and the photo is not simply older or newer, ask the project's owner which one counts.
2. Add the day of the photo to `copies`, in the order of the dates, with the origin `photo`. If it falls
   within the time of the copy before, that copy's `last_seen` moves to the new one.
3. Add each dish that only the photo has, with that day as `photo` and as the date of its price. If a
   newer copy shows that the restaurant dropped it since, it also gets the day of that copy as `gone`.
4. When the photo is older than the first saved price of a dish, add its price to the start of the
   dish's `history`. Such a dish gets no `photo`.

The weekly check does not mark such a dish as gone. When the menu it reads gets the dish, `photo` goes
away and the dish is followed like any other. Keep the photo itself out of git: it can show people and
where it was taken.

### A place known only from photos

1. Add its `slug`, `name`, `address` and `photos` to `data/places.json`.
2. Create its file in `data/menus/`, with the day of the photo as the last copy, and every dish from
   it. The dishes get no `photo`: the page already says that all of them come from one. Pizzas of
   several sizes are separate dishes, such as `Kapričoza 32 cm`.
3. Compare every price with the photo, and add a row to [places.md](places.md) with `Photo` as the
   source.

When archive.org has older menus of the place with prices, enter those by hand too, as copies with the
origin `archive` from before the photo. Always enter the portion: the site compares prices by
weight, so 350 for 100 g and 5900 for 1 kg can follow each other. The copies get rows in
[older-copies.csv](older-copies.csv), with `no` in the last column.

With a newer photo, add its day to `copies`, and to `history` where a price changed. A dish that it
no longer shows gets that day as `gone`, but only when the photo shows the whole menu. If nothing
changed, only `last_seen` of the last copy moves to that day.

A receipt works the same way, with `receipt` in `data/places.json`. It shows only what somebody
ordered, so a dish that a newer one does not have is not `gone`. Enter the price of one piece, write
out what the receipt shortens, and leave out sections. Never record the receipt's numbers or its code.

## Older copies

1. Look for copies of the menu's address on archive.org and save them in `research/`, which git
   ignores.
2. If the menu is already saved, delete its file, because copies can only be added from the oldest to
   the newest. Do this only when nothing gets lost, see [below](#when-a-menu-file-can-be-deleted).
3. Add the copies, oldest first. A menu with several pages needs all its files in one command:

   ```bash
   docker compose run --rm tools-py python -m skupo import <place> 2024-04-05 ../research/file.pdf
   ```

4. Run `check` to add today's menu.
5. Add rows to [older-copies.csv](older-copies.csv) for each older copy that the menu file now lists.
   Copies without a change are not listed. A test fails if a row is missing or left over.

### When a menu file can be deleted

A deleted file is read again from its copies, so all of them must still be there:

| What the menu file has | Can it be deleted? |
| --- | --- |
| Only today's menu | Yes |
| Older copies with `yes` in [older-copies.csv](older-copies.csv) | Yes, if you add all of them again |
| Older copies with `no` | No: today's settings do not read them |
| Changes that the weekly check found (several copies with the origin `site`) | No: those menus were not kept |
| A copy with the origin `photo` | No: its prices were entered by hand |
