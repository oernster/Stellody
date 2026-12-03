"""Which of a station homepage's pictures to try as its logo (RADIO.md FR-R81).

Asked when the directory gives a station no favicon worth showing. Measured on
the hundred most played stations of the United Kingdom and of the United
States: the directory's favicon left 28 and 40 of them as initials tiles; their
homepages gave a usable picture for 23 and 22.

A page names its icons in `<link rel="...">`. An `apple-touch-icon` is a square
logo meant to be shown large, so those come first, the largest stated first;
then the plain icons, largest first; then the two addresses a site answers by
custom. `og:image` is the picture a page offers when it is shared, as often a
banner or a photograph as a logo, so it is tried last (Oliver's ruling,
RADIO.md item 50).

Pure: the page arrives as text and the addresses leave as the page wrote them;
the caller resolves them against the page's own address.
"""

from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser

ICON_RELS = frozenset({"icon", "apple-touch-icon", "apple-touch-icon-precomposed"})
APPLE_TOUCH_PREFIX = "apple-touch-icon"
SHARED_PICTURE = "og:image"
# Where a site keeps its icons by custom, the larger first.
WELL_KNOWN = ("/apple-touch-icon.png", "/favicon.ico")
# The most pictures a homepage's logo is looked for among: each is a request.
MOST_TRIED = 6
SIZE_SEPARATOR = "x"
UNSTATED_PX = 0


@dataclass(frozen=True, slots=True)
class _Declared:
    """One icon a page names: where, how large it says, whether a touch icon."""

    href: str
    px: int
    touch: bool


def _stated_px(sizes: str) -> int:
    """The largest edge a `sizes` attribute states; nought where it states none."""
    largest = UNSTATED_PX
    for size in sizes.lower().split():
        width, _, height = size.partition(SIZE_SEPARATOR)
        if width.isdigit() and height.isdigit():
            largest = max(largest, min(int(width), int(height)))
    return largest


class _PageReader(HTMLParser):
    """Gathers a page's declared icons and the picture it offers when shared."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.declared: list[_Declared] = []
        self.shared: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        """Note an icon link or a shared picture; pass over everything else."""
        named = {key.lower(): (value or "").strip() for key, value in attrs}
        if tag == "link":
            rels = named.get("rel", "").lower().split()
            href = named.get("href", "")
            if href and ICON_RELS.intersection(rels):
                touch = any(rel.startswith(APPLE_TOUCH_PREFIX) for rel in rels)
                px = _stated_px(named.get("sizes", ""))
                self.declared.append(_Declared(href, px, touch))
        elif tag == "meta":
            said = named.get("property", "").lower()
            if said == SHARED_PICTURE and named.get("content"):
                self.shared.append(named["content"])


def icon_addresses(page: str) -> tuple[str, ...]:
    """The pictures to try as a station's logo, most fitting first."""
    reader = _PageReader()
    reader.feed(page)
    reader.close()
    # Stable: icons of one kind and size keep the order the page gives them.
    declared = sorted(reader.declared, key=lambda icon: (not icon.touch, -icon.px))
    addresses = [icon.href for icon in declared]
    addresses.extend(WELL_KNOWN)
    addresses.extend(reader.shared)
    return tuple(dict.fromkeys(addresses))
