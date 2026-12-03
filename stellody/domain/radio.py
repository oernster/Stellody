"""The Radio Browser directory's vocabulary and rules, pure (RADIO.md section 11).

What a station is, what a search asks for, which hosts are mirrors and how a
counted play is answered. Everything here reads values somebody else handed over; the
answers come from the internet, so nothing about them is believed until it has
been checked: every field is taken only when it is the type it should be.

The addresses themselves are built by the transport in infrastructure, since
the only library that encodes a query string counts as network machinery
(invariant 12). This module says WHAT is asked; the transport says it.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum

# The DNS service record naming every mirror of the directory.
MIRROR_SERVICE = "_api._tcp.radio-browser.info"
# Every mirror is a host under this name; nothing outside it is asked anything.
MIRROR_FAMILY = "api.radio-browser.info"
# The name that answers with the list of mirrors when the record does not.
ALL_MIRRORS_HOST = f"all.{MIRROR_FAMILY}"
# The mirrors the directory itself names when neither list can be read: the
# one that answers, since the others once named no longer resolve (Oliver's
# ruling, RADIO.md section 11).
FALLBACK_MIRRORS = (f"de1.{MIRROR_FAMILY}",)

SERVERS_PATH = "/json/servers"
SEARCH_PATH = "/json/stations/search"
CLICK_PATH = "/json/url/{uuid}"


class FacetKind(StrEnum):
    """The lists a search can be narrowed by, each named as its path names it."""

    COUNTRIES = "countries"
    LANGUAGES = "languages"
    TAGS = "tags"
    CODECS = "codecs"


def facet_path(kind: FacetKind) -> str:
    """Where one facet list is read from."""
    return f"/json/{kind.value}"


# How long a facet list may be. Enough for every genre carried by more than a
# handful of stations; asked plainly, the tag list came back alphabetical and
# stopped at "air" (measured 2026-12-02, RADIO.md FR-R12).
FACET_LIMIT = 100
FACET_ORDER = "stationcount"


def facet_parameters() -> Parameters:
    """Ask a facet list biggest first, of working stations, `FACET_LIMIT` long."""
    return (
        ("order", FACET_ORDER),
        ("reverse", _word(True)),
        ("hidebroken", _word(True)),
        ("limit", str(FACET_LIMIT)),
    )


# How many stations one page of a search holds.
PAGE_SIZE = 100
SECONDS_PER_MINUTE = 60
MINUTES_PER_HOUR = 60
HOURS_PER_DAY = 24
SECONDS_PER_DAY = HOURS_PER_DAY * MINUTES_PER_HOUR * SECONDS_PER_MINUTE
# How long a mirror list is trusted before it is found again.
MIRROR_LIST_KEEP_S = SECONDS_PER_DAY
# How long a facet list is trusted.
FACET_KEEP_S = SECONDS_PER_DAY
# How long an identical search is answered from memory, in minutes.
SEARCH_KEEP_MINUTES = 10
SEARCH_KEEP_S = SEARCH_KEEP_MINUTES * SECONDS_PER_MINUTE

# The schemes a station may be streamed over (Oliver's ruling).
STREAM_SCHEMES = ("http://", "https://")
# A station identity as the directory writes it: a UUID in its usual form.
_UUID = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.IGNORECASE
)
TAG_SEPARATOR = ","
# What the directory writes for true in its query strings and flags.
TRUE_WORD = "true"
FALSE_WORD = "false"
HLS_FLAG = 1

Parameters = tuple[tuple[str, str], ...]


class StationOrder(StrEnum):
    """What a search is sorted by, named as the directory names it."""

    POPULAR = "clickcount"
    VOTES = "votes"
    NAME = "name"
    BITRATE = "bitrate"


@dataclass(frozen=True, slots=True)
class Station:
    """One station as the directory describes it."""

    uuid: str
    name: str
    url: str
    url_resolved: str = ""
    homepage: str = ""
    favicon: str = ""
    country: str = ""
    countrycode: str = ""
    language: str = ""
    tags: tuple[str, ...] = ()
    codec: str = ""
    bitrate: int = 0
    hls: bool = False
    votes: int = 0
    clicks: int = 0

    @property
    def stream_url(self) -> str:
        """The address to play: the resolved one where the directory has it."""
        return self.url_resolved or self.url


def is_station_uuid(text: str) -> bool:
    """Whether `text` is a station identity in the directory's form."""
    return _UUID.fullmatch(text) is not None


def is_stream_address(text: str) -> bool:
    """Whether `text` is an http or https address."""
    return text.lower().startswith(STREAM_SCHEMES)


def _text(entry: Mapping[str, object], field: str) -> str:
    """One string field, trimmed; empty when missing or not a string."""
    value = entry.get(field)
    return value.strip() if isinstance(value, str) else ""


def _count(entry: Mapping[str, object], field: str) -> int:
    """One whole number field; nought when missing, negative or not a number."""
    value = entry.get(field)
    if isinstance(value, bool) or not isinstance(value, int):
        return 0
    return max(0, value)


def _tags(entry: Mapping[str, object]) -> tuple[str, ...]:
    """The tags, split and trimmed, empty ones dropped."""
    parts = _text(entry, "tags").split(TAG_SEPARATOR)
    return tuple(tag for tag in (part.strip() for part in parts) if tag)


def station_from(entry: object) -> Station | None:
    """One directory entry as a station; None where it cannot be played.

    An entry needs an identity, a name and an http or https address to be
    worth showing: anything else is a row the listener could never start.
    A resolved address that is not http or https is set aside rather than the
    whole station, since the plain address may still play.
    """
    if not isinstance(entry, Mapping):
        return None
    uuid = _text(entry, "stationuuid")
    name = _text(entry, "name")
    url = _text(entry, "url")
    resolved = _text(entry, "url_resolved")
    if not is_stream_address(resolved):
        resolved = ""
    if not is_stream_address(url):
        url = ""
    if not is_station_uuid(uuid) or not name or not (url or resolved):
        return None
    return Station(
        uuid=uuid,
        name=name,
        url=url or resolved,
        url_resolved=resolved,
        homepage=_text(entry, "homepage"),
        favicon=_text(entry, "favicon"),
        country=_text(entry, "country"),
        countrycode=_text(entry, "countrycode").upper(),
        language=_text(entry, "language"),
        tags=_tags(entry),
        codec=_text(entry, "codec"),
        bitrate=_count(entry, "bitrate"),
        hls=_count(entry, "hls") == HLS_FLAG,
        votes=_count(entry, "votes"),
        clicks=_count(entry, "clickcount"),
    )


def stations_from(payload: object) -> tuple[Station, ...]:
    """Every playable station in a search answer, in the order given."""
    if not isinstance(payload, list):
        return ()
    found = (station_from(entry) for entry in payload)
    return tuple(station for station in found if station is not None)


@dataclass(frozen=True, slots=True)
class StationQuery:
    """What a search asks for. An empty field asks nothing of that field."""

    name: str = ""
    countrycode: str = ""
    language: str = ""
    tags: tuple[str, ...] = ()
    codec: str = ""
    bitrate_min: int = 0
    order: StationOrder = StationOrder.POPULAR
    reverse: bool = True
    hide_broken: bool = True
    offset: int = 0

    def __post_init__(self) -> None:
        """Refuse a negative offset or bitrate, which no page could answer."""
        if self.offset < 0 or self.bitrate_min < 0:
            raise ValueError("a search cannot start or filter below nought")

    def next_page(self) -> StationQuery:
        """The same search, one page further on."""
        return replace(self, offset=self.offset + PAGE_SIZE)

    def parameters(self) -> Parameters:
        """The query string's pairs, in a fixed order so equal queries match."""
        asked: list[tuple[str, str]] = []
        for field, value in (
            ("name", self.name.strip()),
            ("countrycode", self.countrycode.strip().upper()),
            ("language", self.language.strip()),
            ("tagList", TAG_SEPARATOR.join(t.strip() for t in self.tags if t.strip())),
            ("codec", self.codec.strip()),
        ):
            if value:
                asked.append((field, value))
        if self.bitrate_min:
            asked.append(("bitrateMin", str(self.bitrate_min)))
        asked += [
            ("order", self.order.value),
            ("reverse", _word(self.reverse)),
            ("hidebroken", _word(self.hide_broken)),
            ("limit", str(PAGE_SIZE)),
            ("offset", str(self.offset)),
        ]
        return tuple(asked)


def _word(flag: bool) -> str:
    """A flag as the directory spells it in a query."""
    return TRUE_WORD if flag else FALSE_WORD


@dataclass(frozen=True, slots=True)
class Facet:
    """One value a search can be narrowed to, with how many stations carry it."""

    name: str
    stations: int
    # The country code beside a country's name; empty for the other kinds.
    code: str = ""


def facets_from(payload: object) -> tuple[Facet, ...]:
    """Every named value in a facet answer, malformed entries dropped."""
    if not isinstance(payload, list):
        return ()
    found: list[Facet] = []
    for entry in payload:
        if not isinstance(entry, Mapping):
            continue
        name = _text(entry, "name")
        if name:
            found.append(
                Facet(
                    name=name,
                    stations=_count(entry, "stationcount"),
                    code=_text(entry, "iso_3166_1").upper(),
                )
            )
    return tuple(found)


def in_mirror_family(host: str) -> bool:
    """Whether `host` is one of the directory's own mirrors."""
    return host.lower().rstrip(".").endswith(f".{MIRROR_FAMILY}")


def mirrors_named(hosts: Sequence[str]) -> tuple[str, ...]:
    """The mirrors among `hosts`: inside the family, once each, as given."""
    seen: list[str] = []
    for host in hosts:
        name = host.lower().rstrip(".")
        if in_mirror_family(name) and name not in seen:
            seen.append(name)
    return tuple(seen)


def mirrors_from_servers(payload: object) -> tuple[str, ...]:
    """The mirrors a server list names; each appears once per address family."""
    if not isinstance(payload, list):
        return ()
    names = [_text(entry, "name") for entry in payload if isinstance(entry, Mapping)]
    return mirrors_named(names)


Shuffle = Callable[[tuple[str, ...]], tuple[str, ...]]


@dataclass(frozen=True, slots=True)
class DirectoryAnswer:
    """Whether the directory took a counted play, in its own words.

    No vote is ever sent (RADIO.md item 45), so the play count is the one call
    answered in this shape.
    """

    accepted: bool
    message: str


def answer_from(payload: object) -> DirectoryAnswer:
    """The directory's answer to a call; refused when it is not one."""
    if not isinstance(payload, Mapping):
        return DirectoryAnswer(accepted=False, message="")
    accepted = payload.get("ok") is True
    return DirectoryAnswer(accepted=accepted, message=_text(payload, "message"))
