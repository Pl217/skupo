# Maintenance

What runs by itself, and what a person has to do now and then.

## What runs by itself

| Workflow on GitHub | When | What it does |
| --- | --- | --- |
| `update` | Every Monday morning | Checks all menus but those of [sites that refuse GitHub](#sites-that-refuse-github), commits new prices to `master`, publishes the website and opens or closes issues |
| `update-agreed` | Every Monday morning, after `update` | The same for sites that refuse GitHub although their [owner agreed](#when-the-owner-agreed) |
| `publish` | After every push to `master` | Builds the website and puts it on GitHub Pages |
| `standards` | After every push | Runs the same checks as the pre-commit hook, and `recorded-commits`: every commit listed in `.git-blame-ignore-revs` must still exist |
| `reformat` | When Dependabot updates a formatter | Commits the new formatting to its pull request and lists that commit in `.git-blame-ignore-revs`, so that `git blame` skips it. After a rebase it corrects the list |
| `playwright-image` | When Dependabot updates Playwright | Adds the matching Docker image to its pull request |

`update` and `update-agreed` commit to `master`, so run `git pull` before working on the project.

## When something needs a person

| What happened | What to do |
| --- | --- |
| An issue says that a menu looks wrong | Open the menu and compare it with what [`try`](adding-a-place.md#what-try-warns-about) reads. If the new prices are right, run `update` by hand (Actions, "Run workflow") with the place and "trust" (`update-agreed` for a place whose [owner agreed](#when-the-owner-agreed)). If they are not, correct the place's settings or its reader |
| An issue says that a dish may only have a new name | If it is the same dish, add it to [`renamed`](adding-a-place.md#other-settings). The next check joins the two histories. Then close the issue |
| An issue says "no prices found", 403 or a timeout, and the menu reads fine on your computer | The site probably refuses GitHub, see [below](#sites-that-refuse-github) |
| A menu's address is gone | Look for the new one |
| A place closed, or has no menu with prices any more | Remove it from `data/places.json`, delete its file in `data/menus/` and its rows in [older-copies.csv](older-copies.csv), and move it to "Left out" in [places.md](places.md#left-out) |
| Dependabot opens a pull request | Wait for the checks and merge it, never with "squash" or "rebase" |
| A Playwright pull request | Approve the waiting checks after `playwright-image` has added its commit, then merge |
| `reformat` or `recorded-commits` says that a listed commit is lost | On a Dependabot pull request, comment `@dependabot recreate`. On `master`, correct the hash in `.git-blame-ignore-revs`, or remove it if that commit is gone |

An issue about a menu closes by itself once the menu is saved again. On your own computer,
`docker compose run --rm tools-py python -m skupo --trust check <place>` saves a held-back menu.

## Sites that refuse GitHub

Some sites show a bot check or an error to GitHub's servers and their menu to everybody else. These
places have [`refuses_github`](adding-a-place.md#basic-settings), and `update` leaves them out.
Until their owner agrees to be read from GitHub, check them on your own computer now and then, and
commit what changed in `data/menus/`:

```bash
docker compose run --rm tools-py python -m skupo check --refusing
```

This opens no issues and closes none. If a site shows a bot check there too, leave it. To see whether
one lets GitHub in again, run `update` by hand with the place. If it works, remove the setting.

### When the owner agreed

With a written yes from the owner, the place also gets
[`owner_agreed`](adding-a-place.md#basic-settings). `update-agreed` then reads its menu through
[Scrape.do](https://scrape.do/), which opens the site from an address in Serbia and under the scraper's
own name. Never set it without such a yes, keep the letter outside of this repository, and remove the
setting when the owner changes their mind.

- The key is `SCRAPE_DO_API_KEY` in the environment `scrape-do` (Settings, Environments), which only
  `master` can use. Scrape.do wants it in the address of each request, so the scraper never shows
  such an address in a message.
- A place needs two downloads, `robots.txt` and the menu, of 10 credits each. The free 1,000 credits
  a month are enough for about ten places, checked weekly.
- An issue with "Scrape.do answered with status 401" means that the credits are used up or the key
  does not work. 502 means that the site could not be opened; run the workflow again later.

## Menu files

`data/menus/<place>.json` is written by the scraper. Do not edit it by hand, except to add
[prices from a photo](adding-a-place.md#prices-from-a-photo).

| Field | Meaning |
| --- | --- |
| `copies` | The copies of the menu that showed a change, oldest first |
| `copies[].date` | The day of that copy |
| `copies[].origin` | `site`: read by the weekly check. `archive`: an older copy, listed in [older-copies.csv](older-copies.csv). `photo`: a photo of the menu or of a receipt, [entered by hand](adding-a-place.md#prices-from-a-photo) |
| `copies[].edited` | The day the menu says it was changed, if that can be trusted |
| `copies[].last_seen` | The last day the same version was still found. The next change happened after it |
| `items` | The dishes and drinks |
| `items[].id` | The name as the scraper compares it, with the portion if several have the same name |
| `items[].name`, `section`, `kind` | What visitors see, and `food` or `drink` |
| `items[].history` | Each `price` in dinars, with its portion (`size`) and the `date` it applies from |
| `items[].gone` | The first copy that no longer had it |
| `items[].photo` | The day of the photo that shows it, when the menu that the weekly check reads does not have it. Not used for [a place known only from photos](adding-a-place.md#a-place-known-only-from-photos) |

## Updating Playwright by hand

Its npm package and Docker image must have the same version. After changing the version in
`web/package.json`, run `.github/scripts/match-playwright-image.sh`.

## Publishing from a new repository

1. Create an empty public repository with SHA-256 object names. This cannot be changed later.
2. In its settings, under Pages, choose "GitHub Actions" as the source.
3. Push `master` and wait for `publish`.
4. Run `update` by hand once, to see that every restaurant's website lets GitHub in.
