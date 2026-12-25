# Skupo

Prices in restaurants and kafanas in Niš, now and in the past, read from the menus on their own
websites. The site shows how much each dish and the typical dish went up.

- `data/`: the places (`places.json`) and one file per menu with its price history.
- `scraper/`: Python program that downloads the menus and notes new prices. No AI: each kind of
  menu layout has its own reading rule.
- `web/`: the website, a static site in TypeScript (for the latest stable Chrome, Firefox and
  Safari). It warns when a menu has not changed for over six months, and louder after a year;
  its prices then count only up to that last change.

## Commands

Everything runs in Docker. After cloning, turn on the pre-commit hook with
`git config core.hooksPath .githooks`.

| Task | Command |
| --- | --- |
| Check all menus for new prices | `docker compose run --rm tools-py python -m skupo check` |
| Check one menu | `docker compose run --rm tools-py python -m skupo check izvor` |
| Add a saved older copy (oldest first) | `docker compose run --rm tools-py python -m skupo import izvor 2024-04-05 file.pdf` (all files of a menu with several pages) |
| Build the website into `web/dist` | `docker compose run --rm tools-ts pnpm run build` |
| Check the scraper | `docker compose run --rm tools-py sh ../standards/python/check.sh` |
| Check the website | `docker compose run --rm tools-ts pnpm run check` |

A menu that looks wrong (many dishes missing, prices that jumped) is not saved; the command says
why. After looking at the menu, save it with `python -m skupo --trust check <place>`.

A menu file lists a copy only when something changed since the copy before: a price, a new dish or a
missing one. `last_seen` is the last day that version was still found, so a change happened after it.

When a dish disappears and one with a similar name appears, the command prints `maybe renamed`. If
it is the same dish, add the pair to `renamed` (below); the next check joins the two histories.

## Publishing

GitHub does two things by itself (`.github/workflows/`):

- `publish` builds the website and puts it on GitHub Pages after every push to `master`.
- `update` checks all menus every Monday morning, commits the new prices to `master` and publishes
  them. A menu that looks wrong is not saved: it gets an issue, which closes by itself once the
  menu is saved again. Dishes that may only have a new name get an issue too.

To save a menu that was held back but is right, run `update` by hand (Actions, "Run workflow") with
the place and "trust". After `update` ran, `git pull` before working on the project.

To set it up once:

1. Create an empty public repository with SHA-256 object names (it cannot be changed later).
2. In its settings, under Pages, choose "GitHub Actions" as the source.
3. Push `master` and wait for `publish`. Then run `update` by hand once, to see that every
   restaurant's website lets GitHub in.

## Updating Playwright

The npm package and the Docker image of Playwright must have the same version. Dependabot only
updates the package; the `playwright-image` workflow then adds the image of that version to the pull
request. Approve the checks there and merge it. To do it by hand after changing the version in
`web/package.json`, run `.github/scripts/match-playwright-image.sh`.

## Adding a place

One entry in `data/places.json`:

| Field | Meaning |
| --- | --- |
| `slug`, `name`, `address`, `url` | The name in links and file names, what visitors see, and the menu's https address |
| `reader` | The rule for the menu's layout: `price_below` (dish, then a line with the price), `price_at_end` (`Lepinja ... 120,00`), `slash_sizes` (dish, then only `610`, or `610 / 910 / 1500` for three sizes), `after_dash` (`Lepinja - 120 din.`), `one_line` (`Lepinja, 120 din`), `last_number` (`Lepinja 200g 120`), `under_heading` (dish as a heading, `0,3l 340,00` below), `letter_sizes` (pizzas in M, L and XL), `price_between` (dish, then only `1.480`, then `250g`), `name_then_price` (dish, description, then only `1.190`, or `260 / 5.800` for two sizes), `with_code` (`703 Riba 880 RSD`), `weight_then_price` (a PDF with `Lepinja     250g` and the price on one of the next lines), `price_above` (`580 RSD`, then the dish as a heading), `price_glued` (dish, then `500 g1.600 RSD`), `columns` (a PDF with `LEPINJA   200 g   120rsd`), `dinars_in_row` (a PDF with `Качамак 500гр___490 дин.`, or `Лоза (0,03 l) 170 дин. (0,05 l) 200 дин.`), `dots_between` (a PDF with `Lepinja . . . . 200gr . . . . 120.00`), `name_and_translation` (a PDF with the dish, its translation, and `400 din.` below or to the right of that), `spaced_digits` (a PDF with `Lepinja   1 2 0 , 00`), `portions_in_row` (a PDF with `Ćevapi   200/300g   430/650 din`), `category_below` (`Tuna 350/550g` as a heading, then `690/840 din`, then its section), `variants` (dish as a heading, then `650 DIN`, or a price for each kind of meat), `portions_below` (dish as a heading, then `550/950`, then `200gr/400gr`), `sizes_in_heading` (`Krilca 300/500g` as a heading, then `350 / 650 rsd`), `named_sizes` (`Mala 26 · Srednja 36 · Porodična 46710 – 860 – 1350`), `heading_or_line` (dish as a heading or a line, then only `1130`), `price_in_heading` (dish and `560,00 din.` in a heading each, maybe with a heading for each size), `whole_and_half` (dish as a heading, then `410 RSD`, or `280 RSD – 380 RSD` for half and a whole portion), `standard_and_family` (pizza as a heading, then `950 din 1.800 din`) or `price_on_its_own` (dish, then `480 RSD` or `480din`, or only `480` above the dish). For a menu that is a picture: `from_picture` |
| `source` | Only when the menu is not on the restaurant's own site: the name of the site that has it, such as `niskimeni.rs`, which visitors then see with the date of the menu |
| `more_pages` | Only when the menu is spread over several pages: a list of the other addresses, read after `url` |
| `page_titles` | Only when those pages do not say what they list: a title for each page, `url` first, which works like a heading above it |
| `shown_at` | Only when `url` is a file that nobody would want to open, such as the first of many pictures: the page for visitors |
| `links` | Only when the addresses of the menu's files change, such as a PDF with the year in its name: `url` is then the page that links to them, and `links` a list with a part of each address that stays the same |
| `links_host` | Only when those files are on another site: its name, such as `files.example` |
| `columns` | Only for a PDF with columns side by side that each have their own sections: where each column starts and ends in percent of the page, such as `[[0, 50], [50, 100]]` |
| `script`, `areas` | Only for a menu that is a picture, see [below](#a-menu-that-is-a-picture) |
| `names` | Only when names make no sense without the title of their section, such as `Mala` below `Pljeskavice`: by section, the name as the menu has it, in the spelling below, and the full one. For a menu that is a picture, see [below](#a-menu-that-is-a-picture) |
| `food_starts_at`, `drinks_start_at` | Lists of the lines where the menu switches to food or to drinks. It starts with food, unless only `food_starts_at` is given |
| `ends_at` | Only when the page repeats the menu, or has an old one, further down: the line where that starts |
| `sections` | Only when the headings alone do not show the sections: the lines that open one, and the name to show |
| `plain_titles` | `true` when the titles in `sections` are ordinary lines on the page, not headings |
| `dated` | `true` when the page or PDF says truthfully when it was last edited: price changes then get that date. Compare two saved copies first: on some sites prices change and the date does not |
| `renamed` | Dishes the restaurant renamed: the `id` of the old name and of the new one (from `data/menus/`), so that the price history continues. After a second renaming, both old names lead to the newest |

Lines are written the way the scraper compares them: lowercase, Latin, without accents and without
a translation after " / ". "HLEB / BREAD" is `hleb`.

### A menu that is a picture

Some menus are photos or scans, or PDFs made of them. The scraper reads those with Tesseract, five
times at different sizes, and takes the price that most readings agree on. When they do not agree,
the menu is held back like any other that looks wrong. So it is when a price does not end in 0, or
when a name is only nearly one that is known and has another price: that can be another dish. A
missing dish and a new one with the same price in the same section also hold the menu back, because
that can be one dish whose name was misread.

- `reader` is `from_picture`.
- `script` is `cyrillic` or `latin`: how the menu is written.
- `areas` lists the parts to read, in the order of the menu. Each has a `page` (counted through all
  files), a `title`, which is the section, and `columns` and `rows`, pairs of where they start and
  end in percent of the page. Leave drawings and headings out. `"sizes": false` ignores the
  portions where they are printed too small to read. `"one_dish": true` is for a part with a single
  dish: its name can take several rows, and a second, lower price is a small portion.
  `"dotted": true` is for rows of dots between the dish and its price, which are read as words.
- `names` corrects names that are misread or that take two rows, by section: the name as it is
  read, in the spelling above, and the right one. A name that is nearly one of these, or one that
  is already in the menu, is corrected by itself.

Compare every price with the picture before the first commit.
