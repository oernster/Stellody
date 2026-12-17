"""What MusicBrainz knows: which artist a name means and what they released.

**A release group rather than a release, which is why the matching rule can be
as short as it is.** A release group is the album as an idea; its remasters,
deluxe editions and country pressings are releases inside it. So the edition
noise a library carries in its tags does not arrive from here at all; what does
arrive states its own kinds as data rather than in a title. A discography is
listed as releases only because they alone state track counts; they are folded
back into their release groups before anything leaves here. FR-D100.

**A name is only taken as identified where it matches exactly.** A search
answers with everything it thinks plausible, ranked, so accepting the top hit
would file a discography under whichever artist the ranking preferred that day.
Only artists whose name reads the same as the one asked about are returned; two
of those is an ambiguity for somebody to be told about rather than one for this
to resolve on their behalf.

Nothing here opens a connection. It says what to ask and reads what came back;
`fetching.py` is the module that holds the socket.
"""

from __future__ import annotations

from stellody.application.choosing_covers import Wanted, always_wanted
from stellody.domain.album_length import Edition, album_length, is_deluxe
from stellody.domain.credit_evidence import Evidence, EvidenceKind
from stellody.domain.discovery import ReleaseGroup
from stellody.domain.genre_votes import believed
from stellody.domain.matching import ReleaseKind
from stellody.domain.text import catalogue_key, catalogue_name
from stellody.infrastructure.fetching import Fetcher
from stellody.infrastructure.reach import MUSICBRAINZ_HOST, origin

ARTIST_URL = f"{origin(MUSICBRAINZ_HOST)}/ws/2/artist"
RELEASE_GROUP_URL = f"{origin(MUSICBRAINZ_HOST)}/ws/2/release-group"
# Where an artist's editions are listed. FR-D100. A release group states no
# track count and the service refuses to list its editions beside it (both
# measured on 2026-12-17), so a discography is read as editions instead: each
# carries its release group whole, with the title, kinds, date and genres the
# release-group listing used to give, plus its own media and their counts.
RELEASE_URL = f"{origin(MUSICBRAINZ_HOST)}/ws/2/release"
# What each listed edition is asked to carry with it.
RELEASE_INC = "release-groups+media+genres"
RECORDING_URL = f"{origin(MUSICBRAINZ_HOST)}/ws/2/recording"
# Where each kind of held title is looked for: the address, the search field
# the title goes in and the key the answer lists its matches under.
SEARCHED: dict[EvidenceKind, tuple[str, str, str]] = {
    EvidenceKind.ALBUM: (RELEASE_GROUP_URL, "releasegroup", "release-groups"),
    EvidenceKind.TRACK: (RECORDING_URL, "recording", "recordings"),
}
# How many artists a name search may answer with. Only exact matches are kept,
# so this is the width of the net rather than the number offered to anybody.
NAME_LIMIT = 25
# A discography in one ask where it fits. The service caps a page at 100.
GROUP_LIMIT = 100
# The most pages one artist may take. A page comes back full only where there
# is more, so this only stops a service that answers full pages forever: a
# page count is foreign input. Forty pages is 4000 editions, beyond the 2970
# album and EP editions measured for The Rolling Stones on 2026-12-17, the
# largest discography seen (1496 release groups the same day).
MOST_PAGES = 40
# The primary types worth offering. A single is not a record somebody goes
# looking for; everything else is not an album at all.
PRIMARY_WANTED = frozenset({"album", "ep"})
# The primary type marking an EP, which a run may leave out. FR-D101.
PRIMARY_EP = "ep"
# Where a release group states when its first edition came out.
FIRST_RELEASE = "first-release-date"
# What the service calls a secondary type, in the vocabulary the domain uses.
# A type absent from here is carried as OTHER rather than dropped, so a kind
# nobody anticipated is excluded by the offering rule instead of passing as a
# plain album.
SECONDARY_KINDS: dict[str, ReleaseKind] = {
    "live": ReleaseKind.LIVE,
    "remix": ReleaseKind.REMIX,
    "demo": ReleaseKind.DEMO,
    "compilation": ReleaseKind.COMPILATION,
    "soundtrack": ReleaseKind.SOUNDTRACK,
    "dj-mix": ReleaseKind.DJ_MIX,
}


def _escaped(text: str) -> str:
    """A term safe to sit inside a quoted phrase in a search."""
    return text.replace("\\", " ").replace('"', " ")


def _entries(answer: object, key: str) -> list[dict]:
    """The list under this key; empty where the answer is not what was meant.

    A service that changes shape is a service that answers nothing useful,
    which is a better outcome than an exception halfway through a run of 327.
    """
    if not isinstance(answer, dict):
        return []
    found = answer.get(key)
    if not isinstance(found, list):
        return []
    return [entry for entry in found if isinstance(entry, dict)]


def _genres(entry: dict) -> tuple[str, ...]:
    """The genres stated here that are worth believing, by their votes.

    Each genre carries a vote count; one carrying none (else something that
    is not a count) reads as no votes. A stated name is never dropped for
    that alone: `believed` keeps everything where nothing has the votes.
    """
    found = entry.get("genres")
    if not isinstance(found, list):
        return ()
    voted = tuple(
        (str(item["name"]), _votes(item.get("count")))
        for item in found
        if isinstance(item, dict) and item.get("name")
    )
    return believed(voted)


def _votes(count: object) -> int:
    """A vote count as stated; nought for anything that is not one."""
    if isinstance(count, int) and not isinstance(count, bool) and count > 0:
        return count
    return 0


def _kinds_of(entry: dict) -> tuple[ReleaseKind, ...]:
    """The kinds this release group states, in catalogue order."""
    stated = entry.get("secondary-types")
    names = stated if isinstance(stated, list) else []
    found = {
        SECONDARY_KINDS.get(str(name).casefold(), ReleaseKind.OTHER) for name in names
    }
    return tuple(kind for kind in ReleaseKind if kind in found)


class MusicBrainz:
    """The catalogue, asked the three questions a discovery run has for it."""

    def __init__(self, fetcher: Fetcher | None = None) -> None:
        self._fetch = fetcher if fetcher is not None else Fetcher()

    def identify(self, name: str, wanted: Wanted = always_wanted) -> tuple[str, ...]:
        """Every artist whose name reads exactly as this one; usually one."""
        answer = self._fetch.json(
            ARTIST_URL,
            {
                "query": f'artist:"{_escaped(catalogue_name(name))}"',
                "fmt": "json",
                "limit": str(NAME_LIMIT),
            },
            wanted,
        )
        sought = catalogue_key(name)
        return tuple(
            str(entry["id"])
            for entry in _entries(answer, "artists")
            if entry.get("id") and catalogue_key(str(entry.get("name") or "")) == sought
        )

    def credited(
        self, evidence: Evidence, wanted: Wanted = always_wanted
    ) -> tuple[str, ...]:
        """Every artist credited on a title of this name by this artist name.

        An album is searched as a release group and a track as a recording;
        every artist in every credit answered is returned, in order, once.
        """
        url, field, key = SEARCHED[evidence.kind]
        answer = self._fetch.json(
            url,
            {
                "query": (
                    f'{field}:"{_escaped(evidence.title)}"'
                    f' AND artist:"{_escaped(catalogue_name(evidence.artist))}"'
                ),
                "fmt": "json",
                "limit": str(NAME_LIMIT),
            },
            wanted,
        )
        found: dict[str, None] = {}
        for entry in _entries(answer, key):
            for credit in _entries(entry, "artist-credit"):
                artist = credit.get("artist")
                if isinstance(artist, dict) and artist.get("id"):
                    found.setdefault(str(artist["id"]), None)
        return tuple(found)

    def albums_of(
        self, identifier: str, wanted: Wanted = always_wanted
    ) -> tuple[ReleaseGroup, ...]:
        """The albums and EPs this artist released, with genres and length.

        A page of editions at a time, the next asked for only after a full
        one, so an artist who fits on one page costs one request as always.
        The editions are folded back into their albums in the order each
        album is first met. FR-D100.
        """
        editions: list[dict] = []
        for page in range(MOST_PAGES):
            asked = {
                "artist": identifier,
                "type": "album|ep",
                "inc": RELEASE_INC,
                "fmt": "json",
                "limit": str(GROUP_LIMIT),
            }
            if page:
                asked["offset"] = str(page * GROUP_LIMIT)
            entries = _entries(self._fetch.json(RELEASE_URL, asked, wanted), "releases")
            editions.extend(entries)
            if len(entries) < GROUP_LIMIT:
                break
        return _folded(editions)

    def genres_of(
        self, identifier: str, wanted: Wanted = always_wanted
    ) -> tuple[str, ...]:
        """What this artist is said to play; empty where nothing is said."""
        answer = self._fetch.json(
            f"{ARTIST_URL}/{identifier}", {"inc": "genres", "fmt": "json"}, wanted
        )
        if not isinstance(answer, dict):
            return ()
        return _genres(answer)


def _group(entry: dict, tracks: int | None = None) -> ReleaseGroup | None:
    """One release group as the domain knows it; None for one not offered."""
    title = str(entry.get("title") or "").strip()
    primary = str(entry.get("primary-type") or "").casefold()
    if not title or primary not in PRIMARY_WANTED:
        return None
    return ReleaseGroup(
        title=title,
        kinds=_kinds_of(entry),
        genres=_genres(entry),
        # The release group's earliest release, as stated: a year, a year and
        # month or a whole date; empty where it states none. Measured on
        # 2026-09-26. FR-D61.
        released=str(entry.get(FIRST_RELEASE) or "").strip(),
        tracks=tracks,
        ep=primary == PRIMARY_EP,
    )


def _groups(entries: list[dict]) -> list[ReleaseGroup]:
    """The albums and EPs on one page of release groups, length unknown."""
    return [group for group in map(_group, entries) if group is not None]


def _edition(release: dict) -> Edition:
    """One edition: its media's stated counts summed; whether it is deluxe.

    A count that is not a whole number above nought adds nothing, so an
    edition stating none of its media reads as no count at all.
    """
    tracks = sum(
        count
        for medium in _entries(release, "media")
        if isinstance(count := medium.get("track-count"), int)
        and not isinstance(count, bool)
        and count > 0
    )
    title = str(release.get("title") or "")
    note = str(release.get("disambiguation") or "")
    return Edition(tracks=tracks, deluxe=is_deluxe(title, note))


def _folded(releases: list[dict]) -> tuple[ReleaseGroup, ...]:
    """Editions folded into their albums, each album where it was first met.

    An edition is filed by its release group's identifier, else by its title
    where the service gave none, so two albums never share one length.
    """
    groups: dict[str, dict] = {}
    editions: dict[str, list[Edition]] = {}
    for release in releases:
        group = release.get("release-group")
        if not isinstance(group, dict):
            continue
        key = str(group.get("id") or group.get("title") or "")
        groups.setdefault(key, group)
        editions.setdefault(key, []).append(_edition(release))
    found = (
        _group(group, album_length(tuple(editions[key])))
        for key, group in groups.items()
    )
    return tuple(group for group in found if group is not None)
