# Sources

Where menus come from, how far each source can be trusted, and which addresses to leave alone. What
came of each place is in [places.md](places.md).

## Which source to use

| Order | Source | For today's menu | For older menus |
| --- | --- | --- | --- |
| 1 | The restaurant's own site | Yes | |
| 2 | archive.org copies of that site | | Yes |
| 3 | niskimeni.rs, kudanaklopu.com | Only without a usable menu on the restaurant's own site | Only for what archive.org does not have |
| Never | Wolt, Glovo, Donesi and other delivery services | No | No |

When a menu comes from a helper site, visitors see its name and the date of the menu.

## The helper sites

| Site | What it has | Date of a menu | Watch out for |
| --- | --- | --- | --- |
| niskimeni.rs | Price lists that restaurants upload, as PDFs or pictures, on api.niskimeni.rs | From the file | Hidden text in a PDF that differs from what one sees. Its pages also hold the owners' contact details: never publish or commit them |
| kudanaklopu.com | Menus typed in as text | "Datum poslednjeg ažuriranja" on the page | Some have delivery prices, and nothing says so |

## Dine-in or delivery

Only dine-in prices count. Pickup prices do for a place without dine-in. A menu rarely says which it
has, so look for these signs:

| Sign | What it points to | Example |
| --- | --- | --- |
| The same prices as the restaurant's own dated menu | Dine-in | Gusar, Orač, Galija |
| Prices higher than on the own menu by nearly the same percentage | Delivery | Dušanov konak, 25 to 30% |
| A newer menu whose prices are lower than before | The older one was for delivery | KNAPP!, about 20% |
| Sections such as "DEALS" or "BLACK FRIDAY" | Copied from a delivery service | Dva jarana, Riblja konoba |
| Few dishes and smaller portions than on the printed menu | Delivery | Verige |
| The site says that delivery is charged separately | Dine-in | XO Pizza |
| The site says that its prices are from a delivery service | Delivery | Geppetto |
| A web shop on the restaurant's own site, without a word about prices | Taken as dine-in | Lotos, Night & Day |
| The "Dostava" text on kudanaklopu.com | Nothing: the site shows it for every place | Mrak, Brka |

A higher price alone proves nothing: the newer menu can simply be dearer. If the signs disagree, the
place waits in [places.md](places.md#could-be-next) until somebody asks the restaurant.

## Before trusting a file

| Check | Why |
| --- | --- |
| Compare a PDF's text with what it looks like | Some have old prices as hidden text below a picture |
| Compare the dates of two saved copies | On some sites the prices change and the date does not |
| Look at every price of a picture once | Reading of pictures makes mistakes |
| Check that the address and the city fit | Several Serbian restaurants share a name |

## Older copies

[older-copies.csv](older-copies.csv) lists the pages that the older prices come from, nearly all on
archive.org.

| Column | Meaning |
| --- | --- |
| `place` | The `slug` in `data/places.json` |
| `copy_date` | The `date` of the copy in `data/menus/`. The pages of one menu can be from other days, sometimes months apart |
| `address` | The page. For the nine rows on helper sites, the page may have changed since |
| `read_with_current_settings` | `yes`: today's settings read the same prices from it. `no`: it was read with settings that are not kept |

## Addresses to leave alone

Do not open these, by hand or by program.

| Address | Why |
| --- | --- |
| kafanakabak.rs, kafanakabak.com | Kabak's old addresses. The first was hacked in 2022 |
| brzahranatron.com | Tron's old address. Shows the files of unrelated sites |
| kafanagalija.com | Not Kafana Galija's site, which is kafanagalija.rs |
| burrito.rs | Refuses programs in its robots.txt |
| Biser's Cyrillic address, which starts with `xn--` | Cannot be checked by eye. Ask the restaurant first |

These are harmless but useless:

| Address | What it is |
| --- | --- |
| belibagrem.rs, vidovdan.rs | Unrelated blogs |
| dusanovkonak.com | Another Dušanov konak, near Leskovac |
| etnorestoran.co.rs | Another Čardak, near Šabac |
| pricelisto.com, restaurantguru.com, suggesteat.com | Collected prices without dates |
| Facebook, Instagram, Google reviews | Need a sign-in, which is not used here |

## Manners

- Open only the sites in `data/places.json` and their copies on archive.org. For any other, ask the
  project's owner first, also when it is named in these pages.
- Load a handful of pages at a time and respect robots.txt.
- Stop at a bot check, a sign-in or a certificate warning. Do not look for a way around it.
- Keep saved pages out of git, in `research/`: some have people's contact details.
