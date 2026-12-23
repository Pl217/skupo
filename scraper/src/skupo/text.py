"""Turn a saved web page or PDF into the lines a visitor would see."""

import subprocess
import zlib
from html.parser import HTMLParser
from typing import override

from skupo.model import Line

_HIDDEN = frozenset({"script", "style", "noscript", "svg", "template"})
_HEADINGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})
_BLOCKS = _HEADINGS | {"p", "div", "li", "tr", "br", "section", "td", "article"}
_MAX_BYTES = 20_000_000
_PDFTOTEXT = "/usr/bin/pdftotext"


class _Page(HTMLParser):
    """Collects visible text. Scripts are skipped, never run."""

    def __init__(self) -> None:
        super().__init__()
        self.lines: list[Line] = []
        self._parts: list[str] = []
        self._hidden = 0
        self._heading = False

    def flush(self) -> None:
        """End the current line."""
        text = " ".join("".join(self._parts).split())
        if text:
            self.lines.append(Line(text=text, heading=self._heading))
        self._parts.clear()

    @override
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _HIDDEN:
            self._hidden += 1
        if tag in _BLOCKS:
            self.flush()
        if tag in _HEADINGS:
            self._heading = True

    @override
    def handle_endtag(self, tag: str) -> None:
        if tag in _HIDDEN and self._hidden:
            self._hidden -= 1
        if tag in _HEADINGS:
            self.flush()
            self._heading = False

    @override
    def handle_data(self, data: str) -> None:
        if not self._hidden:
            self._parts.append(data)


def html_lines(body: bytes) -> list[Line]:
    """Read the visible lines of a web page.

    Returns:
        The lines in page order, with headings marked.
    """
    if body.startswith(b"\x1f\x8b"):  # archive.org keeps some pages compressed
        body = zlib.decompressobj(31).decompress(body, _MAX_BYTES)
    page = _Page()
    page.feed(body.decode("utf-8", "replace"))
    page.close()
    page.flush()
    return page.lines


def pdf_lines(body: bytes) -> list[Line]:
    """Read the text of a PDF with its columns kept side by side.

    Returns:
        The lines in page order.
    """
    done = subprocess.run(  # noqa: S603 - fixed program and arguments, the PDF goes in on stdin
        [_PDFTOTEXT, "-layout", "-enc", "UTF-8", "-", "-"],
        input=body,
        capture_output=True,
        check=True,
        timeout=60,
    )
    lines = done.stdout.decode("utf-8", "replace").replace("\f", "\n").splitlines()
    return [Line(text=line.strip()) for line in lines if line.strip()]


def menu_lines(body: bytes) -> list[Line]:
    """Read the lines of a menu, whichever format it has.

    Returns:
        The lines in page order.
    """
    return pdf_lines(body) if body.startswith(b"%PDF-") else html_lines(body)
