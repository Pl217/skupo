# Skupo

What restaurants and kafanas in Niš charge, now and in the past: **<https://pl217.github.io/skupo/>**

Skupo ("expensive" in Serbian) reads the menus that restaurants publish, keeps every price change,
and shows how much each dish and the typical dish went up.

## How it works

1. Every Monday a program downloads the menus and reads the prices. It uses fixed rules and text
   recognition, no AI. Menus of [sites that refuse GitHub](docs/maintenance.md#sites-that-refuse-github)
   are checked by hand, or through Scrape.do once their owner agreed.
2. A menu with changes is saved. One that looks wrong, for example with half of its dishes missing,
   is held back and gets a [GitHub issue](https://github.com/Pl217/skupo/issues), so that a person
   can look.
3. The website is built again and published.

Older prices come from copies of the same menus on archive.org. Places without a
usable menu online have prices from photos of printed menus or receipts, entered by hand.

## What is where

| Folder | What it has |
| --- | --- |
| `data/` | The places (`places.json`) and one file per menu with all its prices |
| `scraper/` | The program that reads the menus, in Python |
| `web/` | The website, in TypeScript |
| `docs/` | The pages below |

| Page | Read it to find out |
| --- | --- |
| [Places](docs/places.md) | Which places are on the site, which are not, and why |
| [Sources](docs/sources.md) | Where menus come from, and how to spot delivery prices |
| [Decisions](docs/decisions.md) | The rules of the project and the reasons for them |
| [Adding a place](docs/adding-a-place.md) | How to add a menu, with all settings |
| [Maintenance](docs/maintenance.md) | What to do with a menu that was held back, and how publishing works |

[AGENTS.md](AGENTS.md) is for AI coding agents.

## Running it

You need Git and Docker, nothing else. After cloning, turn on the checks that run before each commit:

```bash
git config core.hooksPath .githooks
```

| Task | Command |
| --- | --- |
| See the website at <http://localhost:5173/> | `docker compose run --rm -p 127.0.0.1:5173:5173 tools-ts pnpm run dev` |
| Check the menus for new prices | `docker compose run --rm tools-py python -m skupo check` |
| Check the menus of [sites that refuse GitHub](docs/maintenance.md#sites-that-refuse-github) | `docker compose run --rm tools-py python -m skupo check --refusing` |
| Check one menu | `docker compose run --rm tools-py python -m skupo check izvor` |
| See how a menu is read, without saving it | `docker compose run --rm tools-py python -m skupo try izvor` |
| Test the scraper | `docker compose run --rm tools-py sh ../standards/python/check.sh` |
| Test the website | `docker compose run --rm tools-ts pnpm run check` |
| Build the website into `web/dist` | `docker compose run --rm tools-ts pnpm run build` |
