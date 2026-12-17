"""What the library is missing, worked out from what it holds.

Pure: no I/O, no framework, no clock. Everything a catalogue said arrives here
as values and leaves as values, so a whole run can be exercised with no source,
no network and no library on disk.

**The gap is the whole point.** An offer of a record already on the shelf spends
the listener's attention and teaches them to distrust the rest of the list, so
nothing held is ever offered back. That rule is worth more than completeness:
where the two conflict, the offer goes.

**Genre scopes both ends.** It decides which artists are asked about, which is
what keeps a run naming a subset somebody chose rather than an inventory of
everything they own; it also decides what is kept from the answers. A candidate
stating no genre at all is kept regardless: dropping what a catalogue failed to
describe would quietly narrow discovery to the well-catalogued, which is the
opposite of finding what is missing.
"""

from __future__ import annotations

from dataclasses import dataclass

from stellody.domain.album import Album
from stellody.domain.album_length import long_enough
from stellody.domain.genres import chosen_in
from stellody.domain.including import OWN_ALBUMS, Including
from stellody.domain.matching import ReleaseKind, ReleaseMatch, matched
from stellody.domain.narrowing import Narrowing, narrowed_to
from stellody.domain.overrides import AlbumField
from stellody.domain.release_years import ANY_YEAR, ReleaseYears
from stellody.domain.text import comparison_key, is_various_artists, year_of

# The kinds worth offering. A plain album states none of them, so an empty set
# is the ordinary case. A record whose kinds are not all in here is left alone:
# a hits package by an artist already held is noise rather than a discovery; an
# unrecognised kind is excluded by the same test rather than needing a list of
# its own.
OFFERED_KINDS = frozenset({ReleaseKind.LIVE, ReleaseKind.REMIX, ReleaseKind.DEMO})
# What a DJ mix may state beside the kinds offered. FR-D80. MusicBrainz files a
# mix as Compilation plus DJ-mix: measured on 2026-10-02, 29 of the 32 mixes in
# Oliver's last answer said both. The mix is the record; the compilation mark
# only says it is made of other people's tracks. The same two kinds mark a held
# album as one to ask about by series (`catalogued_compilation`, FR-D82).
MIX_KINDS = frozenset({ReleaseKind.DJ_MIX, ReleaseKind.COMPILATION})


@dataclass(frozen=True, slots=True)
class ReleaseGroup:
    """An album a catalogue says an artist made.

    `genres` holds what the catalogue stated, in its own words. Reading them
    into the catalogue happens here rather than at the boundary, so a source
    that states nothing and a source that states something unrecognised are the
    same case and are handled once.

    `released` is the first release date the catalogue stated, as it stated
    it; empty where it stated none. FR-D61. `tracks` is how long the album
    is by `album_length`; None where no edition said. FR-D100. `ep` marks
    one the catalogue types an EP rather than an album. FR-D101.
    """

    title: str
    kinds: tuple[ReleaseKind, ...] = ()
    genres: tuple[str, ...] = ()
    released: str = ""
    tracks: int | None = None
    ep: bool = False

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValueError("an offered album needs a title")
        if self.tracks is not None and self.tracks < 1:
            raise ValueError("an album's stated length is at least one track")

    def long_enough(self, fewest: int, unstated: bool = False) -> bool:
        """Whether this album reaches the run's minimum length. FR-D100."""
        return long_enough(self.tracks, fewest, unstated)

    @property
    def year(self) -> int | None:
        """The year this album was first released; None where nobody said."""
        return year_of(self.released)

    @property
    def match(self) -> ReleaseMatch:
        """How this album is compared against the ones already held."""
        return matched(self.title, self.kinds)

    @property
    def is_offered(self) -> bool:
        """Whether this kind of record is one worth putting in front of anybody.

        A DJ mix is: it is a set somebody made, not a package of what they
        already made. FR-D80. A compilation that is no mix stays noise.
        """
        kinds = set(self.kinds)
        if ReleaseKind.DJ_MIX in kinds:
            kinds -= MIX_KINDS
        return kinds <= OFFERED_KINDS

    def offered_with(self, mixes: bool) -> bool:
        """Offered, unless it is a DJ mix and mixes were left out. FR-D85."""
        return self.is_offered and (mixes or ReleaseKind.DJ_MIX not in self.kinds)

    @property
    def states_no_genre(self) -> bool:
        """True where the catalogue described this album with nothing usable."""
        return not catalogue_genres(self.genres)


@dataclass(frozen=True, slots=True)
class SimilarArtist:
    """An artist a catalogue considers similar to one already held."""

    name: str
    identifier: str = ""

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("a similar artist needs a name")


@dataclass(frozen=True, slots=True)
class Gaps:
    """What one source artist turned out to be missing.

    Where `series` is set, `artist` names a series of compilations rather than
    anybody; the albums are its missing volumes. FR-D69, FR-D74.
    """

    artist: str
    albums: tuple[ReleaseGroup, ...] = ()
    artists: tuple[SimilarArtist, ...] = ()
    series: bool = False

    @property
    def is_empty(self) -> bool:
        """True where this artist yielded nothing worth writing down."""
        return not self.albums and not self.artists


@dataclass(frozen=True, slots=True)
class LastRun:
    """A completed run as the discovery file carries it: what, plus what for.

    The two travel together rather than being read separately. A run's answer
    means nothing without the genres that scoped it, since those decide which
    artists were asked about at all: the same library asked about Folk and
    asked about Rock produces two unlike files; neither says so on its own.

    One reading answers both for the reason the estimate takes one reading of
    the pace: a file replaced between two reads would put one run's genres
    above another run's gaps, which is worse than either alone.

    A file written before the genres were recorded carries none, which reads
    as an empty tuple rather than as a failure. Nothing about the gaps changes;
    what is absent is only the line saying what was asked for. The years the
    run was asked for travel the same way and for the same reason. FR-D64.
    """

    gaps: tuple[Gaps, ...] = ()
    ticked: tuple[str, ...] = ()
    years: ReleaseYears = ANY_YEAR
    # What the run widened to; a file written before this reads as nothing
    # more, mixes offered, which is what such a run did. FR-D85.
    including: Including = OWN_ALBUMS


def catalogue_genres(stated: tuple[str, ...]) -> tuple[str, ...]:
    """What the catalogue's own genre names mean here, alphabetically.

    Each stated name is read on its own rather than joined into one string,
    since a catalogue hands over a list and joining it would invent a separator
    the rules would then have to split back out.
    """
    named: set[str] = set()
    for value in stated:
        named.update(chosen_in(value))
    return tuple(sorted(named))


def wanted_by(stated: tuple[str, ...], ticked: tuple[str, ...]) -> bool:
    """Whether a thing described like this is one of the genres asked for.

    Something the catalogue could not describe is wanted whatever was ticked,
    which is the deliberate asymmetry: a gap nobody has catalogued is still a
    gap; it is the listener rather than this rule who can tell.
    """
    named = catalogue_genres(stated)
    if not named:
        return True
    return any(name in named for name in ticked)


def held_by_artist(albums: tuple[Album, ...]) -> dict[str, frozenset[ReleaseMatch]]:
    """What each album artist is already held to have, ready to compare.

    Built once for a whole run rather than per artist, since an album is read
    the same way however many times it is asked about. Keyed by
    `comparison_key`, so an artist filed under two spellings holds everything
    filed under either: reported on 2026-09-26, "Dennis De Laat" and "Dennis
    de Laat" each had the other's album offered back. Read through `held_for`.
    """
    held: dict[str, set[ReleaseMatch]] = {}
    for album in albums:
        held.setdefault(comparison_key(album.identity.album_artist), set()).add(
            matched(album.identity.title)
        )
    return {artist: frozenset(found) for artist, found in held.items()}


def names_beyond(names: tuple[str, ...], others: tuple[str, ...]) -> tuple[str, ...]:
    """The names that are none of the others, however either is spelled."""
    known = {comparison_key(other) for other in others}
    return tuple(name for name in names if comparison_key(name) not in known)


def held_for(
    held: dict[str, frozenset[ReleaseMatch]], artist: str
) -> frozenset[ReleaseMatch]:
    """What this artist is held to have, however their name is spelled."""
    return held.get(comparison_key(artist), frozenset())


def still_to_ask(
    gathered: tuple[Gaps, ...], known: dict[str, tuple[str, ...]]
) -> tuple[tuple[str, str], ...]:
    """Every candidate still to ask about, each once, in the order met.

    Counted before any of them is asked, so the total a bar is measured
    against is the truth rather than a guess revised as it goes.
    """
    asking: dict[str, str] = {}
    for gaps in gathered:
        for candidate in gaps.artists:
            if candidate.identifier and candidate.identifier not in known:
                asking.setdefault(candidate.identifier, candidate.name)
    return tuple(asking.items())


def playing_something_ticked(
    candidates: tuple[SimilarArtist, ...],
    known: dict[str, tuple[str, ...]],
    ticked: tuple[str, ...],
) -> tuple[SimilarArtist, ...]:
    """Those of these candidates playing something that was ticked.

    A candidate nothing is known about is kept rather than dropped, on the
    same ground as every other undescribed one: silence from a catalogue is
    not a statement that somebody plays the wrong thing.
    """
    return tuple(
        candidate
        for candidate in candidates
        if wanted_by(known.get(candidate.identifier, ()), ticked)
    )


def source_artists(
    albums: tuple[Album, ...], ticked: tuple[str, ...], compilations: bool = False
) -> tuple[str, ...]:
    """The artists a run will ask about, in the library's own order.

    **A compilation is asked about by its track credits or not at all.** Its
    album artist names nobody in particular, so asking about that was one
    request telling nobody anything while every artist on its tracks went
    unasked: reported by Oliver on 2026-09-13, measured as 24 credits on one
    album. Whether they are asked about is the listener's choice. FR-D05,
    FR-D51.

    Narrowing already answers "which albums name any of these genres", using
    the resolved genre the listener sees rather than the tag underneath it, so
    that question is asked of it rather than answered a second time here.

    Nothing ticked means nothing to ask about. The dialog does not offer a run
    in that state, so this never happens by accident; it is stated anyway,
    because narrowing reads an empty ask as no narrowing at all and would
    otherwise hand back the whole library.
    """
    if not ticked:
        return ()
    narrowing = Narrowing(field=AlbumField.GENRE, wanted=ticked)
    found: list[str] = []
    # One artist spelled two ways is asked about once, under the spelling met
    # first: the catalogue answers the same for both, so asking twice only
    # showed the same answer twice. Reported on 2026-09-26.
    seen: set[str] = set()
    for album in narrowed_to(albums, narrowing):
        if not album.identity.is_compilation:
            named: tuple[str, ...] = (album.identity.album_artist,)
        elif compilations:
            named = album.artists
        else:
            named = ()
        for artist in named:
            key = comparison_key(artist)
            if key not in seen and not is_various_artists(artist):
                seen.add(key)
                found.append(artist)
    return tuple(found)


def held_matches(albums: tuple[Album, ...]) -> frozenset[ReleaseMatch]:
    """How every album in this collection is compared, as one set."""
    return frozenset(matched(album.identity.title) for album in albums)


def albums_missing(
    held: frozenset[ReleaseMatch],
    offered: tuple[ReleaseGroup, ...],
    ticked: tuple[str, ...],
    years: ReleaseYears = ANY_YEAR,
    mixes: bool = True,
) -> tuple[ReleaseGroup, ...]:
    """The offered albums that are worth showing and are not already held.

    Order is the catalogue's own, since it arrived in whatever order the
    catalogue thought best and this has no better opinion. The years apply to
    the album offered, never to what the library holds. FR-D60, FR-D61. A DJ
    mix only while mixes are included. FR-D85.
    """
    return tuple(
        group
        for group in offered
        if group.offered_with(mixes)
        and group.match not in held
        and wanted_by(group.genres, ticked)
        and years.admits(group.year)
    )


def everything_offered(
    released: tuple[ReleaseGroup, ...],
    years: ReleaseYears = ANY_YEAR,
    mixes: bool = True,
) -> tuple[ReleaseGroup, ...]:
    """What a candidate artist has worth showing, all of it unheld. FR-D31.

    A sibling of `albums_missing` with two of its three tests gone; that is
    the whole point of it existing separately rather than as an argument to
    that one. A candidate artist is one the library holds NOTHING by, so there
    is no held set to compare against and every record they made is missing;
    the ticked genres chose which artists to offer, so applying them again here
    would hide the rest of a discography from somebody who went looking for it
    on purpose.

    The offering rule is the one test that survives, because a hits package is
    noise wherever it turns up. The years are the other: a run
    asked about the 1980s showing a candidate's 2020s on expanding would hand
    back what it was asked to leave out. FR-D65. So does the run's choice on
    DJ mixes, for the same reason. FR-D85.
    """
    return tuple(
        group
        for group in released
        if group.offered_with(mixes) and years.admits(group.year)
    )


def artists_missing(
    held: tuple[str, ...], offered: tuple[SimilarArtist, ...]
) -> tuple[SimilarArtist, ...]:
    """The similar artists the library does not already hold.

    Compared on the same normalisation albums are compared on, so an artist
    held as `The Police` is not offered back as `the police`. A catalogue
    naming one twice offers it once.
    """
    known = {comparison_key(name) for name in held}
    found: list[SimilarArtist] = []
    seen: set[str] = set()
    for artist in offered:
        key = comparison_key(artist.name)
        if key in known or key in seen:
            continue
        seen.add(key)
        found.append(artist)
    return tuple(found)
