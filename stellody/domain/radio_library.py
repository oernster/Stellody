"""What Radio mode remembers, as pure rules (RADIO.md section 13).

Favourites, what was played, the listener's own stations, how often a station
has failed, the M3U text favourites travel in and the initials a station
without a logo is drawn with. Times arrive as arguments; nothing here reads a
clock.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace

from stellody.domain.radio import Station, is_stream_address

# How many stations the recent list holds.
RECENT_LIMIT = 50
# Plays failed in a row before a station is marked as possibly offline.
OFFLINE_AFTER_FAILURES = 3
# The identity a listener's own station takes: never in the directory's form.
CUSTOM_PREFIX = "custom-"
# How many letters a fallback tile carries; what it shows with none.
INITIALS = 2
NO_INITIALS = "?"
M3U_HEADER = "#EXTM3U"
M3U_ENTRY = "#EXTINF:-1,"
M3U_INFO = "#EXTINF:"
M3U_COMMENT = "#"
M3U_NAME_SEPARATOR = ","


@dataclass(frozen=True, slots=True)
class Favourite:
    """A station the listener keeps, where they put it, under what name."""

    station: Station
    added_at: float
    order: int
    custom_name: str = ""

    @property
    def name(self) -> str:
        """The name shown: the listener's own where they gave one."""
        return self.custom_name or self.station.name

    def renamed(self, name: str) -> Favourite:
        """The same favourite under a new name; blank returns to its own."""
        return replace(self, custom_name=" ".join(name.split()))


@dataclass(frozen=True, slots=True)
class Played:
    """One play of a station: when it began and how long it lasted."""

    uuid: str
    played_at: float
    duration_s: float = 0.0


def recent(plays: Iterable[Played], limit: int = RECENT_LIMIT) -> tuple[str, ...]:
    """Each station played, once, newest first, at most `limit`."""
    seen: list[str] = []
    for play in sorted(plays, key=lambda one: one.played_at, reverse=True):
        if play.uuid not in seen:
            seen.append(play.uuid)
        if len(seen) == limit:
            break
    return tuple(seen)


def placed(order: tuple[str, ...], uuid: str, row: int) -> tuple[str, ...]:
    """The order with `uuid` put before what stood at `row` (FR-R61).

    `row` counts the order as it stood before the move, which is what a drop
    sees: a station dragged down past its own place lands one row higher once
    it has left that place. Rows past the end put it last.
    """
    rest = list(order)
    if uuid in rest:
        if rest.index(uuid) < row:
            row -= 1
        rest.remove(uuid)
    rest.insert(max(0, min(row, len(rest))), uuid)
    return tuple(rest)


@dataclass(frozen=True, slots=True)
class StationHealth:
    """How a station's recent plays went."""

    failures: int = 0
    last_failure_at: float | None = None

    @property
    def may_be_offline(self) -> bool:
        """Whether enough plays in a row have failed to say so."""
        return self.failures >= OFFLINE_AFTER_FAILURES

    def failed(self, at: float) -> StationHealth:
        """One more failure in a row."""
        return StationHealth(failures=self.failures + 1, last_failure_at=at)

    def started(self) -> StationHealth:
        """A play that started clears the count."""
        return StationHealth()


def custom_identity(number: int) -> str:
    """The identity of the listener's station numbered `number`."""
    return f"{CUSTOM_PREFIX}{number}"


def is_custom(uuid: str) -> bool:
    """Whether an identity is one of the listener's own stations."""
    return uuid.startswith(CUSTOM_PREFIX)


def custom_number(uuid: str) -> int | None:
    """The number inside a listener's station identity; None for any other."""
    digits = uuid[len(CUSTOM_PREFIX) :]
    return int(digits) if is_custom(uuid) and digits.isdigit() else None


def custom_station(number: int, name: str, url: str) -> Station:
    """The listener's own station as a station; refused without an address."""
    if not is_stream_address(url.strip()):
        raise ValueError(f"not an http or https address: {url!r}")
    tidy = " ".join(name.split()) or url.strip()
    return Station(uuid=custom_identity(number), name=tidy, url=url.strip())


@dataclass(frozen=True, slots=True)
class M3uEntry:
    """One station named in an M3U file."""

    name: str
    url: str


def m3u_text(entries: Iterable[M3uEntry]) -> str:
    """An extended M3U naming each entry, one line of title then its address."""
    lines = [M3U_HEADER]
    for entry in entries:
        lines += [f"{M3U_ENTRY}{' '.join(entry.name.split())}", entry.url]
    return "\n".join(lines) + "\n"


def m3u_entries(text: str) -> tuple[M3uEntry, ...]:
    """The http and https entries of an M3U, each with the title before it.

    An entry with no title line is named by its address.
    """
    found: list[M3uEntry] = []
    title = ""
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith(M3U_INFO):
            _info, _sep, title = line.partition(M3U_NAME_SEPARATOR)
            title = title.strip()
        elif line and not line.startswith(M3U_COMMENT):
            if is_stream_address(line):
                found.append(M3uEntry(name=title or line, url=line))
            title = ""
    return tuple(found)


def initials(name: str) -> str:
    """Up to `INITIALS` letters for a tile: each word's first letter or digit."""
    letters = [word[0] for word in name.split() if word[0].isalnum()]
    if not letters:
        return NO_INITIALS
    return "".join(letters[:INITIALS]).upper()
