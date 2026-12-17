"""Asking two catalogues what a library is missing, without asking anything.

Every answer here is handed to the client rather than fetched, so what is
tested is the reading of an answer and the turning of a failure into something
the service above knows what to do with. The fetcher itself is tested against a
real service in `test_fetching.py`; neither client holds a socket, which is why
they can be asked everything here without one.
"""

from __future__ import annotations

import pytest

from stellody.application.choosing_covers import Wanted, always_wanted
from stellody.domain.credit_evidence import Evidence, EvidenceKind
from stellody.domain.matching import ReleaseKind
from stellody.infrastructure.catalogue import (
    ARTIST_URL,
    GROUP_LIMIT,
    MOST_PAGES,
    RECORDING_URL,
    RELEASE_GROUP_URL,
    RELEASE_INC,
    RELEASE_URL,
    MusicBrainz,
)
from stellody.infrastructure.similarity import ALGORITHM, SIMILAR_URL, ListenBrainz

# How many similar artists the tests ask for. The figure a run uses is settled
# in the application layer; here it only has to be a number.
SOME = 10


class Answering:
    """A fetcher handing back one prepared answer and recording the ask.

    Address and parameters are kept apart rather than joined into a URL, so
    what is asserted is what the client asked for rather than how the fetcher
    happens to spell it.
    """

    def __init__(self, body: object, *following: object) -> None:
        # One answer per ask, in order, the last repeated: a single answer is
        # every answer, which is what every test but the paging ones wants.
        self._bodies = (body, *following)
        self.addresses: list[str] = []
        self.parameters: list[dict[str, str]] = []
        self.wanted: list[Wanted] = []

    def json(
        self,
        address: str,
        parameters: dict[str, str],
        wanted: Wanted = always_wanted,
    ) -> object:
        """Record what was asked for, then answer with the next prepared body."""
        asked = len(self.addresses)
        self.addresses.append(address)
        self.parameters.append(dict(parameters))
        self.wanted.append(wanted)
        return self._bodies[min(asked, len(self._bodies) - 1)]


def fetching(body: object, *following: object) -> Answering:
    """A fetcher stand-in that answers with these and remembers the asking."""
    return Answering(body, *following)


def released(*groups: dict) -> dict:
    """An artist's editions as the release listing answers: one per group.

    Each group carries the identifier its title gives it, so two groups stay
    two albums; each edition states no track list. FR-D100.
    """
    return {
        "releases": [
            {"release-group": {"id": str(group.get("title")), **group}, "media": []}
            for group in groups
        ]
    }


def page_of(count: int, first: int = 0) -> dict:
    """One page of editions, each of its own album, numbered from `first`."""
    return released(
        *(
            {"title": f"Album {number}", "primary-type": "Album"}
            for number in range(first, first + count)
        )
    )


class TestHandingTheQuestionDown:
    """A client passes on whether anybody still wants the answer."""

    def test_every_question_carries_whether_it_is_still_wanted(self) -> None:
        """Otherwise a request in flight outlives the run that asked it."""
        given: Wanted = lambda: False
        fetch = fetching({"artists": []})
        MusicBrainz(fetch).identify("U2", given)
        MusicBrainz(fetch).albums_of("id", given)
        MusicBrainz(fetch).genres_of("id", given)
        ListenBrainz(fetch).similar_to("id", SOME, given)
        assert fetch.wanted == [given, given, given, given]

    def test_a_caller_with_nothing_to_stop_leaves_it_alone(self) -> None:
        """The default is a question nobody has to answer."""
        fetch = fetching({"artists": []})
        MusicBrainz(fetch).identify("U2")
        assert fetch.wanted == [always_wanted]


class TestIdentifyingAnArtist:
    """A name is only taken as identified where it matches exactly."""

    def test_one_exact_match_is_the_artist(self) -> None:
        """The ordinary case, being the only one that yields a lookup."""
        body = {"artists": [{"id": "u2-id", "name": "U2"}]}
        fetch = fetching(body)
        assert MusicBrainz(fetch).identify("U2") == ("u2-id",)
        assert fetch.addresses == [ARTIST_URL]

    def test_a_ranked_near_miss_is_not_the_artist(self) -> None:
        """Accepting the top hit files a discography under whoever ranked first."""
        body = {"artists": [{"id": "other", "name": "U2 Tribute Band"}]}
        assert MusicBrainz(fetching(body)).identify("U2") == ()

    def test_two_exact_matches_are_both_returned(self) -> None:
        """Ambiguity is an answer for somebody to be told about."""
        body = {
            "artists": [
                {"id": "us", "name": "Nirvana"},
                {"id": "uk", "name": "nirvana"},
            ]
        }
        assert MusicBrainz(fetching(body)).identify("Nirvana") == ("us", "uk")

    def test_an_entry_with_no_identifier_is_passed_over(self) -> None:
        """Nothing can be looked up by an artist with no identifier."""
        body = {"artists": [{"name": "U2"}]}
        assert MusicBrainz(fetching(body)).identify("U2") == ()

    def test_a_quote_in_a_name_cannot_break_the_search(self) -> None:
        """A term goes inside a quoted phrase, so it may not carry one."""
        fetch = fetching({"artists": []})
        MusicBrainz(fetch).identify('The "Band"')
        assert '"Band"' not in fetch.parameters[0]["query"]

    @pytest.mark.parametrize("body", [[], "not a dict", {"artists": "not a list"}])
    def test_an_answer_of_the_wrong_shape_names_nobody(self, body: object) -> None:
        """A service that changed shape answers nothing, rather than raising."""
        assert MusicBrainz(fetching(body)).identify("U2") == ()

    def test_a_name_typed_without_its_accents_is_the_artist(self) -> None:
        """Measured on 2026-09-27: this artist was reported as unknown. FR-D08."""
        body = {"artists": [{"id": "hc", "name": "Hernán Cattáneo"}]}
        assert MusicBrainz(fetching(body)).identify("Hernan Cattaneo") == ("hc",)

    def test_a_discogs_number_is_left_out_of_the_search(self) -> None:
        fetch = fetching({"artists": [{"id": "jobe", "name": "JOBE"}]})
        assert MusicBrainz(fetch).identify("JOBE (10)") == ("jobe",)
        assert "(10)" not in fetch.parameters[0]["query"]


class TestWhoIsCreditedOnATitle:
    """What a catalogue credits on a held title, for settling a shared name."""

    def test_an_album_is_searched_as_a_release_group(self) -> None:
        body = {
            "release-groups": [
                {"artist-credit": [{"artist": {"id": "anyma-milleri"}}]},
                {"artist-credit": [{"artist": {"id": "anyma-milleri"}}, "junk"]},
            ]
        }
        fetch = fetching(body)
        piece = Evidence(EvidenceKind.ALBUM, "Genesys", "Anyma")
        assert MusicBrainz(fetch).credited(piece) == ("anyma-milleri",)
        assert fetch.addresses == [RELEASE_GROUP_URL]
        assert 'releasegroup:"Genesys"' in fetch.parameters[0]["query"]

    def test_a_track_is_searched_as_a_recording(self) -> None:
        body = {
            "recordings": [
                {
                    "artist-credit": [
                        {"artist": {"id": "giorgia"}},
                        {"artist": {"id": "avalon"}},
                    ]
                }
            ]
        }
        fetch = fetching(body)
        piece = Evidence(EvidenceKind.TRACK, "You Caress", "Avalon")
        assert MusicBrainz(fetch).credited(piece) == ("giorgia", "avalon")
        assert fetch.addresses == [RECORDING_URL]
        assert 'artist:"Avalon"' in fetch.parameters[0]["query"]

    @pytest.mark.parametrize(
        "body", [[], {"recordings": "no"}, {"recordings": [{"artist-credit": 3}]}]
    )
    def test_an_answer_of_the_wrong_shape_credits_nobody(self, body: object) -> None:
        piece = Evidence(EvidenceKind.TRACK, "Circles", "Nero")
        assert MusicBrainz(fetching(body)).credited(piece) == ()


class TestWhatAnArtistReleased:
    """Release groups, which is why the matching rule can be short."""

    def test_albums_arrive_with_their_kinds_and_genres(self) -> None:
        """Kinds as data rather than words in a title."""
        body = released(
            {
                "title": "Secret World Live",
                "primary-type": "Album",
                "secondary-types": ["Live"],
                "genres": [{"name": "Rock"}],
            }
        )
        fetch = fetching(body)
        found = MusicBrainz(fetch).albums_of("pg-id")
        assert fetch.addresses == [RELEASE_URL]
        assert fetch.parameters[0]["inc"] == RELEASE_INC
        assert found[0].title == "Secret World Live"
        assert found[0].kinds == (ReleaseKind.LIVE,)
        assert found[0].genres == ("Rock",)

    def test_a_kind_nobody_anticipated_is_carried_as_other(self) -> None:
        """Excluded by the offering rule rather than passing as a plain album."""
        body = released(
            {
                "title": "An Interview",
                "primary-type": "Album",
                "secondary-types": ["Interview"],
            }
        )
        found = MusicBrainz(fetching(body)).albums_of("id")
        assert found[0].kinds == (ReleaseKind.OTHER,)
        assert not found[0].is_offered

    def test_a_single_is_not_a_record_somebody_goes_looking_for(self) -> None:
        """Only albums and EPs are offered."""
        body = released(
            {"title": "A Single", "primary-type": "Single"},
            {"title": "An EP", "primary-type": "EP"},
            {"title": "", "primary-type": "Album"},
        )
        found = MusicBrainz(fetching(body)).albums_of("id")
        assert [group.title for group in found] == ["An EP"]

    def test_a_genre_list_of_the_wrong_shape_states_nothing(self) -> None:
        """An album described oddly is kept and marked as undescribed."""
        body = released(
            {"title": "A Record", "primary-type": "Album", "genres": "Rock"}
        )
        assert MusicBrainz(fetching(body)).albums_of("id")[0].genres == ()


class TestALongDiscography:
    """A full page means there is more; only then is the next one asked for.

    The service answers at most GROUP_LIMIT editions a request, so one ask
    used to stop every artist there: measured on 2026-12-17, The Rolling
    Stones carry 2970 album and EP editions at MusicBrainz. Paging only past a full
    page leaves every artist who fits costing exactly what they always did.
    """

    def test_an_artist_who_fits_is_asked_about_once(self) -> None:
        """No offset, no second request."""
        fetch = fetching(page_of(GROUP_LIMIT - 1))
        found = MusicBrainz(fetch).albums_of("id")
        assert len(found) == GROUP_LIMIT - 1
        assert len(fetch.addresses) == 1
        assert "offset" not in fetch.parameters[0]

    def test_a_full_page_asks_for_the_next_and_keeps_both(self) -> None:
        """The second page picks up where the first stopped, in order."""
        fetch = fetching(page_of(GROUP_LIMIT), page_of(1, GROUP_LIMIT))
        found = MusicBrainz(fetch).albums_of("id")
        assert [group.title for group in found][-2:] == [
            f"Album {GROUP_LIMIT - 1}",
            f"Album {GROUP_LIMIT}",
        ]
        assert fetch.parameters[1]["offset"] == str(GROUP_LIMIT)
        assert len(fetch.addresses) == 2

    def test_a_service_that_never_stops_is_stopped(self) -> None:
        """A page count is foreign input, so it is capped rather than believed."""
        fetch = fetching(page_of(GROUP_LIMIT))
        MusicBrainz(fetch).albums_of("id")
        assert len(fetch.addresses) == MOST_PAGES


class TestWhatAnArtistPlays:
    """The lookup that makes the result filter affordable."""

    def test_the_genres_are_read(self) -> None:
        """One ask per candidate per run, so it has to answer usefully."""
        body = {"genres": [{"name": "Rock"}, {"name": "Pop"}]}
        fetch = fetching(body)
        assert MusicBrainz(fetch).genres_of("pg-id") == ("Rock", "Pop")
        assert fetch.addresses == [f"{ARTIST_URL}/pg-id"]

    def test_an_answer_of_the_wrong_shape_says_nothing(self) -> None:
        """Which keeps the candidate rather than dropping it."""
        assert MusicBrainz(fetching([])).genres_of("id") == ()

    def test_a_nameless_genre_is_passed_over(self) -> None:
        """A genre with no name describes nothing."""
        body = {"genres": [{"name": ""}, {"count": 3}, "Rock"]}
        assert MusicBrainz(fetching(body)).genres_of("id") == ()

    def test_a_genre_voted_for_once_beside_real_ones_is_dropped(self) -> None:
        """Nirvana as MusicBrainz answered on 2026-09-30; a count that is not a
        count reads as no votes at all."""
        body = {
            "genres": [
                {"name": "grunge", "count": 67},
                {"name": "electronic", "count": 1},
                {"name": "psytrance", "count": "many"},
                {"name": "noise rock", "count": True},
            ]
        }
        assert MusicBrainz(fetching(body)).genres_of("id") == ("grunge",)

    def test_an_album_s_genres_are_held_to_the_same_rule(self) -> None:
        body = released(
            {
                "title": "A Record",
                "primary-type": "Album",
                "genres": [
                    {"name": "house", "count": 4},
                    {"name": "rock", "count": 1},
                ],
            }
        )
        (album,) = MusicBrainz(fetching(body)).albums_of("id")
        assert album.genres == ("house",)


class TestWhoResemblesWhom:
    """The other half of a run, hence the reason there are two services."""

    def test_the_artists_arrive_ranked_as_the_service_ranked_them(self) -> None:
        """No opinion of ours is applied; it knows more about it than we do."""
        body = [
            {"artist_mbid": "a", "name": "Talk Talk"},
            {"artist_mbid": "b", "name": "The Blue Nile"},
        ]
        fetch = fetching(body)
        found = ListenBrainz(fetch).similar_to("pg-id", SOME)
        assert [artist.name for artist in found] == ["Talk Talk", "The Blue Nile"]
        assert fetch.addresses == [SIMILAR_URL]
        assert fetch.parameters[0]["algorithm"] == ALGORITHM

    def test_only_as_many_as_were_wanted(self) -> None:
        """Ten is the figure the plan settled on, applied here."""
        body = [{"artist_mbid": str(n), "name": f"Artist {n}"} for n in range(20)]
        assert len(ListenBrainz(fetching(body)).similar_to("id", SOME)) == SOME

    def test_an_entry_nobody_could_be_told_about_is_passed_over(self) -> None:
        """A candidate with no name is not a candidate."""
        body = [{"artist_mbid": "a", "name": ""}, "not a dict", {"name": "Real"}]
        found = ListenBrainz(fetching(body)).similar_to("id", SOME)
        assert [artist.name for artist in found] == ["Real"]

    def test_an_answer_of_the_wrong_shape_resembles_nobody(self) -> None:
        """A service that changed shape loses one artist, not a run."""
        assert ListenBrainz(fetching({"error": "no"})).similar_to("id", SOME) == ()
