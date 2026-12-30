"""The command line: check menus for new prices, add a saved copy, or try the settings."""

import argparse
import datetime
import os
import re
import subprocess
import sys
import zlib
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from skupo.fetch import FetchError, ScrapeDo, directly, fetch, fetch_linked, fetch_script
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
from skupo.model import Line, Origin
from skupo.names import key, left_out
from skupo.picture import picture_lines
from skupo.readers import read_dishes
from skupo.report import Report
from skupo.store import load_menu, load_places, save_menu
from skupo.text import edited_on, menu_lines, script_lines
from skupo.trial import Look, describe

if TYPE_CHECKING:
    from collections.abc import Sequence

    from skupo.fetch import Get
    from skupo.model import Dish, Menu
    from skupo.store import Place

# What a page can cause that is broken, or built differently than last time.
_BAD_PAGE = (FetchError, subprocess.SubprocessError, zlib.error, LookupError, TypeError, ValueError)
# The environment variable with the key for Scrape.do. Never print what is in it.
_KEY = "SCRAPE_DO_API_KEY"


def _read(place: Place, pages: Sequence[bytes]) -> list[Line]:
    if place.script:
        return picture_lines(pages, place.script, place.areas)
    if place.script_part:
        return [line for page in pages for line in script_lines(page, *place.script_part)]
    lines: list[Line] = []
    for title, page in zip(place.page_titles or [""] * len(pages), pages, strict=True):
        lines += [Line(text=title, heading=True)] if title else []
        lines += menu_lines(page, place.columns)
    return lines


def _download(place: Place, get: Get = directly) -> list[bytes]:
    if place.script_part:
        return [fetch_script(place.url, place.script_part[0], get)]
    first = (
        fetch_linked(place.url, place.links, place.links_host, get)
        if place.links
        else [fetch(place.url, get)]
    )
    return [*first, *(fetch(url, get) for url in place.more_pages)]


def _at_pickup(dishes: Sequence[Dish], discount: int) -> list[Dish]:
    return [replace(dish, price=round(dish.price * (100 - discount) / 100)) for dish in dishes]


def _offers_pickup(lines: Sequence[Line], discount: int) -> bool:
    percent = re.compile(rf"(?<!\d){discount}\s?%")  # often on a line of its own
    return any("preuzimanje" in key(line.text) for line in lines) and any(
        percent.search(line.text) for line in lines
    )


def _known(data: Path, place: Place) -> Menu:
    menu = connect(load_menu(data, place.slug), place.renamed)
    return replace(menu, items=tuple(item for item in menu.items if not left_out(item.name)))


def _look(place: Place, menu: Menu, pages: Sequence[bytes]) -> Look:
    """Read one copy, which can have several pages, and compare it with what is known.

    Returns:
        What was read, and what looks wrong.
    """
    lines = _read(place, pages)
    read = read_dishes(lines, place.layout)
    doubts: list[str] = []
    likely = [d for d in read if d.price >= place.lowest_price and not left_out(d.name)]
    if place.pickup_discount:
        likely = _at_pickup(likely, place.pickup_discount)
        if not _offers_pickup(lines, place.pickup_discount):
            doubts.append(f"the menu does not mention {place.pickup_discount}% off for pickup")
    if place.script:
        named, unclear = spell(likely, menu, place.names)
        doubts += unclear
    else:
        named = name_in_full(likely, place.names)
    named = [dish for dish in named if not left_out(dish.name)]
    found = use_new_names(identify(named), place.renamed)
    if place.script:
        doubts += swapped(menu, found)
    doubts += mixed_up(menu, likely, place.names)
    doubts += [f"price not read for sure: {line.text}" for line in lines if line.unsure]
    days = [day for page in pages if place.dated and (day := edited_on(page))]
    return Look(
        lines=lines,
        read=read,
        named=named,
        found=found,
        wrong=problems(menu, found) + doubts,
        edited=max(days, default=None),
    )


def _add(  # noqa: PLR0913 - all but the first three are named
    data: Path,
    place: Place,
    pages: Sequence[bytes],
    *,
    date: str,
    origin: Origin,
    trust: bool,
    report: Report,
) -> list[str]:
    """Read one copy and save it, unless it looks wrong.

    Returns:
        What looks wrong; empty when the copy was saved.
    """
    menu = _known(data, place)
    look = _look(place, menu, pages)
    if look.wrong and not (trust and look.found):
        return list(look.wrong)
    menu = add_copy(menu, look.found, date=date, origin=origin, edited=look.edited)
    save_menu(data, place.slug, menu)
    print(f"{place.slug}: {len(look.found)} items on {date}")
    renamed = maybe_renamed(menu)
    report.saved(place, renamed)
    for old, new in renamed:
        print(f'{place.slug}: maybe renamed: "{old}": "{new}"')
    return []


def _check(
    data: Path, places: Sequence[Place], ways: Sequence[Get], *, trust: bool, report: Report
) -> int:
    """Check places. When a menu cannot be read one way, the next of `ways` is tried.

    Returns:
        1 when at least one menu was not saved.
    """
    date = datetime.datetime.now(ZoneInfo("Europe/Belgrade")).date().isoformat()
    held = 0
    for place in places:
        reasons: list[str] = []
        for get in ways:
            try:
                pages = _download(place, get)
                wrong = _add(
                    data, place, pages, date=date, origin=Origin.SITE, trust=trust, report=report
                )
            except _BAD_PAGE as error:  # the other menus must still be checked
                wrong = [str(error) if isinstance(error, FetchError) else repr(error)]
            if not wrong:
                break
            reasons += [reason for reason in wrong if reason not in reasons]
        else:
            held += 1
            report.held(place, reasons)
            print(f"{place.slug}: NOT SAVED, please look: " + "; ".join(reasons), file=sys.stderr)
    return 1 if held else 0


def _check_through_scrape_do(
    data: Path, places: Sequence[Place], key: str, *, trust: bool, report: Report
) -> int:
    ways = [ScrapeDo(key, from_home=False), ScrapeDo(key, from_home=True)]  # the cheap one first
    result = _check(data, places, ways, trust=trust, report=report)
    print(f"Scrape.do: about {sum(way.credits for way in ways)} credits used")
    return result


def _try(data: Path, place: Place, files: Sequence[Path]) -> int:
    try:
        pages = [file.read_bytes() for file in files] or _download(place)
        menu = _known(data, place)
        look = _look(place, menu, pages)
    except _BAD_PAGE as error:
        print(f"{place.slug}: cannot be read: {error}", file=sys.stderr)
        return 1
    print(*describe(place, look), sep="\n")
    return 1 if look.wrong else 0


def main(arguments: Sequence[str] | None = None) -> int:
    """Run the command line.

    Returns:
        0 when every menu was saved, 1 when at least one needs a person to look at it.
    """
    parser = argparse.ArgumentParser(prog="skupo", description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("../data"), help="the data folder")
    parser.add_argument("--trust", action="store_true", help="save even if the menu looks wrong")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="download menus and note new prices")
    check.add_argument(
        "slug", nargs="*", help="places to check; when left out, all but those for --agreed"
    )
    check.add_argument(
        "--agreed",
        action="store_true",
        help="check places that refuse GitHub although their owner agreed, through Scrape.do; "
        f"its key must be in {_KEY}",
    )
    check.add_argument("--report", type=Path, help="write the GitHub issues to open to this file")
    saved = commands.add_parser("import", help="add a saved copy; oldest copies first")
    saved.add_argument("slug")
    saved.add_argument("date", type=lambda text: datetime.date.fromisoformat(text).isoformat())
    saved.add_argument("file", type=Path, nargs="+", help="every page of the menu")
    saved.add_argument(
        "--origin", type=Origin, choices=[Origin.SITE, Origin.ARCHIVE], default=Origin.ARCHIVE
    )
    trial = commands.add_parser("try", help="show how a menu is read, without saving it")
    trial.add_argument("slug")
    trial.add_argument("file", type=Path, nargs="*", help="saved pages; downloaded when left out")
    options = parser.parse_args(arguments)

    places = load_places(options.data)
    asked = options.slug if options.command == "check" else [options.slug]
    if unknown := sorted(set(asked) - places.keys()):
        parser.error(f"no menu to download for {', '.join(unknown)}")
    report = Report()
    if options.command == "check":
        named = [places[slug] for slug in options.slug]
        # Taken out, so that the programs that read PDFs and pictures do not get it.
        scrape_do_key = os.environ.pop(_KEY, "").strip() if options.agreed else ""
        if options.agreed and not scrape_do_key:
            parser.error(f"--agreed needs a key in {_KEY}")
        if options.agreed and not all(place.owner_agreed for place in named):
            parser.error("--agreed is only for places whose owner agreed")
        chosen = named or [
            place for place in places.values() if place.owner_agreed == options.agreed
        ]
        result = (
            _check_through_scrape_do(
                options.data, chosen, scrape_do_key, trust=options.trust, report=report
            )
            if options.agreed
            else _check(options.data, chosen, [directly], trust=options.trust, report=report)
        )
        if options.report:
            report.write(options.report)
        return result
    if options.command == "try":
        return _try(options.data, places[options.slug], options.file)
    wrong = _add(
        options.data,
        places[options.slug],
        [file.read_bytes() for file in options.file],
        date=options.date,
        origin=options.origin,
        trust=options.trust,
        report=report,
    )
    if wrong:
        print(f"{options.slug} {options.date}: NOT SAVED: " + "; ".join(wrong), file=sys.stderr)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
