"""How long an album is, judged from its editions. FR-D100.

Pure: no I/O, no framework, no clock.

**An album is its editions, which disagree.** A catalogue states a track count
for each edition rather than for the album: measured on 2026-12-17, Radiohead's
"Pablo Honey" runs from 12 to 17 tracks across fifteen editions and "My Iron
Lung" from 1 to 8 across eleven. So one number has to be chosen.

**The most common length, unless a deluxe edition is longer.** Ruled by Oliver
on 2026-12-17. The length most editions share is the album as people know it;
a promo or a one-track pressing cannot drag it down. A deluxe edition is the
exception he asked for, so an album whose ordinary pressings are short but
whose deluxe edition is full still counts as full.

**An unstated length is left out unless asked for.** An album no edition of
which states a count is dropped while there is a minimum, since nothing shows
it reaches one; a box in the Discover dialog keeps such albums instead. Ruled
by Oliver on 2026-12-17, reversing a first ruling that kept them. With no
minimum at all every album is kept, stated or not.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

# What a run asks for unless told otherwise: an album rather than an EP or a
# single dressed as one. Oliver's figure, 2026-12-17.
DEFAULT_FEWEST_TRACKS = 10
# A minimum that admits everything, for a listener who wants EPs as well and
# for a run recorded before there was a minimum at all.
ANY_LENGTH = 0
# The word marking a deluxe edition, in its title or in the note telling it
# apart from the others. Measured on 2026-12-17 in both places: "Taylor Swift
# (deluxe)" by its title; "deluxe edition" and "deluxe box set" by their notes.
DELUXE = "deluxe"


@dataclass(frozen=True, slots=True)
class Edition:
    """One edition of an album: how many tracks it states, whether deluxe.

    A count of nought is an edition whose track list nobody has entered,
    which says nothing about its length, so it is read as no count at all.
    """

    tracks: int
    deluxe: bool = False

    def __post_init__(self) -> None:
        if self.tracks < 0:
            raise ValueError("an edition cannot hold fewer than no tracks")


def is_deluxe(title: str, note: str = "") -> bool:
    """Whether an edition with this title and note is a deluxe one."""
    return DELUXE in f"{title} {note}".casefold()


def album_length(editions: tuple[Edition, ...]) -> int | None:
    """How long the album these are editions of is; None where none says.

    The most common stated length, a tie going to the longer, since a tie is
    a disagreement the minimum should not settle against the listener. Then
    the longest deluxe edition where that is longer still.
    """
    counted = [edition for edition in editions if edition.tracks]
    if not counted:
        return None
    shared = Counter(edition.tracks for edition in counted)
    common = max(shared, key=lambda tracks: (shared[tracks], tracks))
    deluxe = [edition.tracks for edition in counted if edition.deluxe]
    return max([common, *deluxe])


def long_enough(tracks: int | None, fewest: int, unstated: bool = False) -> bool:
    """Whether an album of this length reaches the minimum.

    An unknown length passes only where unknown lengths were asked for; also
    where there is no minimum to reach.
    """
    if tracks is None:
        return unstated or fewest <= ANY_LENGTH
    return tracks >= fewest
