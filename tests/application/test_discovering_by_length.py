"""FR-D100: a run offers only albums long enough, by the rule it was asked.

Driven against the hand-written catalogues, so what is asserted is which
albums reach the answer, never anything a network did.
"""

from __future__ import annotations

from dataclasses import replace

from discovery_support import (
    ROCK,
    Catalogue,
    Similarity,
    Waits,
    make_album,
    never,
    nothing,
)
from test_discovering_series import SeriesCatalogue, run_over

from stellody.application.admitting import Admitting
from stellody.application.carrying_over import carried_over
from stellody.application.discovering import Discovery
from stellody.application.expanding import Expansion
from stellody.application.values import RunOutcome, RunReport, SourceFailure
from stellody.domain.album_length import ANY_LENGTH, DEFAULT_FEWEST_TRACKS
from stellody.domain.credit_evidence import Evidence, EvidenceKind
from stellody.domain.discovery import Gaps, LastRun, ReleaseGroup, SimilarArtist
from stellody.domain.including import OWN_ALBUMS, Including

FULL = ReleaseGroup(title="A Full Album", tracks=DEFAULT_FEWEST_TRACKS)
SHORT = ReleaseGroup(title="An EP", tracks=DEFAULT_FEWEST_TRACKS - 1)
UNSTATED = ReleaseGroup(title="Nobody Counted")
LONG_EP = ReleaseGroup(title="A Long EP", tracks=DEFAULT_FEWEST_TRACKS, ep=True)
U2 = "u2-id"


def offered(including: Including) -> list[str]:
    """The titles a run over one held U2 album offers, under these choices."""
    catalogue = Catalogue(
        identities={"U2": (U2,)}, albums={U2: (FULL, SHORT, UNSTATED)}
    )
    service = Discovery(catalogue=catalogue, similarity=Similarity(), pause=Waits())
    report = service.run(
        (make_album("U2", "The Joshua Tree"),),
        ROCK,
        nothing,
        never,
        including=including,
    )
    return [album.title for gaps in report.gaps for album in gaps.albums]


class TestARun:
    def test_only_full_albums_by_default(self) -> None:
        assert offered(OWN_ALBUMS) == [FULL.title]

    def test_unstated_lengths_when_asked_for(self) -> None:
        assert offered(Including(unstated=True)) == [FULL.title, UNSTATED.title]

    def test_a_lower_minimum_lets_the_ep_in(self) -> None:
        chosen = Including(fewest_tracks=SHORT.tracks)
        assert offered(chosen) == [FULL.title, SHORT.title]

    def test_no_minimum_offers_every_length(self) -> None:
        assert offered(Including(fewest_tracks=ANY_LENGTH)) == [
            FULL.title,
            SHORT.title,
            UNSTATED.title,
        ]

    def test_an_ep_is_left_out_by_default_and_offered_when_asked(self) -> None:
        """FR-D101, through a whole run."""
        catalogue = Catalogue(identities={"U2": (U2,)}, albums={U2: (FULL, LONG_EP)})
        service = Discovery(catalogue=catalogue, similarity=Similarity(), pause=Waits())

        def titles(including: Including) -> list[str]:
            report = service.run(
                (make_album("U2", "The Joshua Tree"),),
                ROCK,
                nothing,
                never,
                including=including,
            )
            return [album.title for gaps in report.gaps for album in gaps.albums]

        assert titles(OWN_ALBUMS) == [FULL.title]
        assert titles(Including(eps=True)) == [FULL.title, LONG_EP.title]

    def test_the_answer_says_what_minimum_it_was_found_under(self) -> None:
        chosen = Including(fewest_tracks=8, unstated=True)
        catalogue = Catalogue(identities={"U2": (U2,)})
        report = Discovery(
            catalogue=catalogue, similarity=Similarity(), pause=Waits()
        ).run((make_album("U2", "Boy"),), ROCK, nothing, never, including=chosen)
        assert report.including == chosen

    def test_an_artist_of_short_albums_alone_is_no_placeholder(self) -> None:
        """The series stage reads whole discographies: a short album is still
        an album there. Filtered, this artist would be taken for a name that
        tags compilations and their series would be asked about."""
        catalogue = Catalogue(albums={"giza djs": (SHORT,)})
        series = SeriesCatalogue()
        run_over((make_album("Giza Djs", "Held", "House"),), series, catalogue)
        assert series.asked == []


class TestTheCatalogueInFront:
    def test_albums_below_the_minimum_are_left_out_in_order(self) -> None:
        catalogue = Catalogue(albums={U2: (SHORT, FULL, UNSTATED)})
        found = Admitting(catalogue, OWN_ALBUMS).albums_of(U2)
        assert found == (FULL,)

    def test_every_other_question_is_asked_straight_through(self) -> None:
        catalogue = Catalogue(
            identities={"U2": (U2,)},
            genres={U2: ("Rock",)},
            credits={"Boy": (U2,)},
        )
        front = Admitting(catalogue, OWN_ALBUMS)
        assert front.identify("U2") == (U2,)
        assert front.genres_of(U2) == ("Rock",)
        assert front.credited(Evidence(EvidenceKind.ALBUM, "Boy", "U2")) == (U2,)


class TestExpanding:
    def test_a_candidate_shows_only_what_reaches_the_runs_minimum(self) -> None:
        catalogue = Catalogue(albums={U2: (SHORT, FULL, UNSTATED)})
        expansion = Expansion(catalogue=catalogue, pause=Waits())
        assert expansion.releases_of(U2) == (FULL,)
        chosen = Including(fewest_tracks=ANY_LENGTH)
        assert len(expansion.releases_of(U2, including=chosen)) == 3


class TestCarryingOver:
    """An artist this run failed on keeps what the last run knew, held to
    this run's minimum; a series' volumes never are, having no lengths."""

    def earlier(self, including: Including) -> LastRun:
        return LastRun(
            gaps=(
                Gaps(
                    artist="U2",
                    albums=(FULL, SHORT, UNSTATED),
                    artists=(SimilarArtist(name="Echo"),),
                ),
                Gaps(artist="Adapt", albums=(UNSTATED,), series=True),
            ),
            including=including,
        )

    def failed(self, including: Including) -> RunReport:
        return RunReport(
            outcome=RunOutcome.COMPLETED,
            failed=(
                SourceFailure(artist="U2", reason="refused"),
                SourceFailure(artist="Adapt", reason="refused"),
            ),
            including=including,
        )

    def test_short_and_unstated_albums_are_not_carried(self) -> None:
        carried = carried_over(self.failed(OWN_ALBUMS), self.earlier(OWN_ALBUMS))
        by_artist = {gaps.artist: gaps for gaps in carried.gaps}
        assert by_artist["U2"].albums == (FULL,)
        assert by_artist["Adapt"].albums == (UNSTATED,)

    def test_candidates_come_across_only_under_the_same_minimum(self) -> None:
        same = carried_over(self.failed(OWN_ALBUMS), self.earlier(OWN_ALBUMS))
        lower = replace(OWN_ALBUMS, fewest_tracks=ANY_LENGTH)
        other = carried_over(self.failed(OWN_ALBUMS), self.earlier(lower))
        unstated = replace(OWN_ALBUMS, unstated=True)
        also = carried_over(self.failed(OWN_ALBUMS), self.earlier(unstated))
        assert [gaps.artists for gaps in same.gaps if gaps.artist == "U2"] == [
            (SimilarArtist(name="Echo"),)
        ]
        assert [gaps.artists for gaps in other.gaps if gaps.artist == "U2"] == [()]
        assert [gaps.artists for gaps in also.gaps if gaps.artist == "U2"] == [()]

    def test_candidates_come_across_only_under_the_same_choice_on_eps(
        self,
    ) -> None:
        """FR-D101: candidates checked with EPs in front are not this run's."""
        with_eps = replace(OWN_ALBUMS, eps=True)
        carried = carried_over(self.failed(OWN_ALBUMS), self.earlier(with_eps))
        assert [gaps.artists for gaps in carried.gaps if gaps.artist == "U2"] == [()]

    def test_an_ep_is_not_carried_into_a_run_leaving_eps_out(self) -> None:
        earlier = LastRun(
            gaps=(Gaps(artist="U2", albums=(FULL, LONG_EP)),),
            including=replace(OWN_ALBUMS, eps=True),
        )
        carried = carried_over(self.failed(OWN_ALBUMS), earlier)
        assert [gaps.albums for gaps in carried.gaps if gaps.artist == "U2"] == [
            (FULL,)
        ]
