"""What a check found that needs a person, written as GitHub issues."""

import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from skupo.store import Place


def _quoted(lines: Iterable[str]) -> str:
    # Indented text is shown as it is: nothing a website sends can become a link or a mention.
    return "\n".join("    " + " ".join(line.split()) for line in lines)


class Report:
    """The issues to open, and the titles of those that are solved."""

    def __init__(self) -> None:
        """Start without issues."""
        self._open: list[dict[str, str]] = []
        self._close: list[str] = []

    def held(self, place: Place, problems: Iterable[str]) -> None:
        """Note a menu that was not saved."""
        workflow = "update-agreed" if place.owner_agreed else "update"
        body = f"""\
The menu of {place.name} was not saved. The website keeps showing the last good prices.

Menu: {place.shown_at or place.url}

What looks wrong:

{_quoted(problems)}

If the menu really changed like this, open Actions, choose "{workflow}" and run it with the place
`{place.slug}` and "trust" ticked. If it was read wrongly, its entry in `data/places.json` or its
reading rule needs a change.

This issue closes by itself once the menu is saved again.
"""
        self._open.append({"title": f"Menu held back: {place.name}", "body": body})

    def saved(self, place: Place, renamed: Iterable[tuple[str, str]]) -> None:
        """Note a menu that was saved, and dishes in it that may only have a new name."""
        self._close.append(f"Menu held back: {place.name}")
        pairs = [f'"{old}": "{new}"' for old, new in renamed]
        if not pairs:
            return
        body = f"""\
These dishes of {place.name} disappeared while similar ones appeared (old name, new name):

{_quoted(pairs)}

Menu: {place.shown_at or place.url}

For each pair that is the same dish, add the line to `renamed` of `{place.slug}` in
`data/places.json`: the next check joins their price histories. Then close this issue.
"""
        self._open.append({"title": f"Maybe renamed: {place.name}", "body": body})

    def write(self, file: Path) -> None:
        """Save the report for the script that opens and closes the issues."""
        file.write_text(json.dumps({"open": self._open, "close": self._close}), "utf-8")
