# Decisions

What was decided about this project and why. If you change one, change its row. The places these
rules were applied to are in [places.md](places.md).

## Which places

| Decision | Why |
| --- | --- |
| As many places in Niš and around it as there is good data for | The more places, the more the site says about prices in the city |
| Better no place than a wrong price | People compare prices here, and one wrong menu spoils the trust in all |
| Only places that serve food; cake cafés, bakeries and drink-only bars are out | The site is about eating out |
| Fast food counts too, also a kiosk with only a few bar tables or another spot to eat at | People eat there, and its prices rise like the others |
| Of a hotel, only its restaurant | The rest is not food |
| Two restaurants with one owner are two places | Their prices can differ, as with Izvor and Milin Izvor |

## Which prices

| Decision | Why |
| --- | --- |
| Dine-in prices; pickup prices only for a place without dine-in | They are what a guest pays |
| When the menu gives a discount for pickup, and the place has no dine-in, the lower price counts (`pickup_discount`) | It is what one pays there, and the page says so |
| No prices from Wolt, Glovo, MisterD or similar | They are higher than in the restaurant |
| Wolt, Glovo and MisterD may be opened to compare with | Helper sites copy their menus without saying so, and [a comparison shows it](sources.md#comparing-with-a-delivery-service) |
| A web shop on a restaurant's own site counts as dine-in, unless it says otherwise | Nothing shows that they differ, and it is the restaurant's own word |
| The restaurant's own site comes first, helper sites only fill gaps | Fewer hands between the menu and us |
| Offers for certain hours are left out | They are not the regular price |
| No reviews, and no other facts about the places | Google shows them only after a sign-in and forbids storing them |

## Reading menus

| Decision | Why |
| --- | --- |
| A site that refuses GitHub is read from there only with its owner's written yes; until then its menu is checked by hand. For a menu on a helper site, the owner of that site decides | The refusal is respected, and the owner can lift it |
| No AI in the scraper: only rules and text recognition (Tesseract) | The same menu must always give the same prices, and every rule can be tested |
| A menu that looks wrong is not saved; it opens a GitHub issue | A person has to look, and the other menus go on |
| Prices from photos of a menu are entered by hand, and only photos that the project's owner gives, with their date | Every photo is different, so the scraper would need new settings for each. The weekly check leaves these dishes alone, and visitors see that they come from a photo |
| A place whose menu is found nowhere online may be known only from such a photo | It is what guests pay, and visitors see the date of the photo instead of a link |
| A receipt that the project's owner gives counts like a photo of a menu, also when the restaurant delivered the food itself | It shows what was really paid, if only for a few dishes, without the higher prices of a delivery service. The page says that it is not the whole menu |
| Drinks are read too | It is easier than leaving them out, and visitors can hide them |
| What the project's owner does not want on the site is left out everywhere, by a fingerprint of its name in [names.py](../scraper/src/skupo/names.py) | Otherwise the next check would add it again. The fingerprint does not show what it is |
| Prices under 50 dinars are ignored, unless somebody checked them (`lowest_price`) | Mostly a digit is missing, but some sauces and slices of bread do cost 30 or 40 |
| Dishes with the same name are left out, unless somebody named them apart (`names`) | Following the wrong one would invent a price change |
| Only copies where something changed are recorded, from the earliest day they were seen | Otherwise the data would grow every week without saying anything new |
| A price change gets the date of the menu when the menu says it truthfully | It is closer to the day of the change than the day of our visit |
| Dishes that a restaurant renamed keep their history | The price rise is what matters, not the name |
| A section that a menu clearly gets wrong is left out, or only its portions (`mistakes`) | The rest of the menu is still good |
| Clear typos in portions are corrected | "100kom" of flatbread is a slip |

## Showing them

| Decision | Why |
| --- | --- |
| The main percentage counts only food; drinks have their own | They rise differently |
| A place is written the way it writes its own name, also with unusual capitals: ChaIRSKI, KNAPP! | Guests recognize it, and the capitals can mean something: ChaIRSKI hides "Irski", Irish |
| Everything is in Latin script | One script to search in, whichever the menu uses |
| The restaurant's own sections are kept | Guests know them from the menu |
| A menu unchanged for six months gets a warning, after a year a stronger one | The prices are then probably higher |
| A menu about two years old may be shown when nothing newer is found and the place is open | The warning tells visitors, and the next price rise can be seen |
| The percentages of an old menu count only up to its last change | Nobody knows what its prices did after that |
| No yearly percentage in the first three months | It would blow up small changes |
| The site is made for the latest stable Chrome, Firefox and Safari | Less code than with support for old browsers |

## Settled for single places

| Place | Decision | Why |
| --- | --- | --- |
| Izvor | The scanned menu of October 2019 is not typed in by hand | Too much work for one copy |
| Nemir | The beer pages stay out | The selection changes too often to compare |
| Vidovdan | Both variants of the bean dish are kept | They are two dishes with two prices |
| Sale Amfora | Stays, although its prices have not changed since 2023 | The warning tells visitors |
| Crna ovca | Its ice cream is on the site, although places with only sweets are left out | The project's owner wants it: a chain with a clear price list |
| XO Pizza | The Grande sandwiches have the price in a photo of the menu in the restaurant, 440, not the 500 on its site at that time | It is what guests there paid |
