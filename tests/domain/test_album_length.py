"""FR-D100: how long an album is; whether it is long enough to offer.

The editions below are Radiohead's as MusicBrainz listed them on 2026-12-17:
the shapes the rule was ruled against, not invented ones.
"""

from __future__ import annotations

import pytest

from stellody.domain.album_length import (
    ANY_LENGTH,
    DEFAULT_FEWEST_TRACKS,
    Edition,
    album_length,
    is_deluxe,
    long_enough,
)
from stellody.domain.discovery import ReleaseGroup
from stellody.domain.including import OWN_ALBUMS, Including

# "Pablo Honey": ten editions of 12, four of 13, one of 17.
PABLO_HONEY = tuple(Edition(count) for count in (12,) * 10 + (13,) * 4 + (17,))
# "My Iron Lung": one of 1, one of 2, five of 4, one of 5, three of 8.
MY_IRON_LUNG = tuple(Edition(count) for count in (1, 2) + (4,) * 5 + (5,) + (8,) * 3)


class TestHowLongAnAlbumIs:
    def test_the_length_most_editions_share(self) -> None:
        assert album_length(PABLO_HONEY) == 12

    def test_a_short_promo_cannot_drag_it_down(self) -> None:
        assert album_length(MY_IRON_LUNG) == 4

    def test_a_tie_goes_to_the_longer(self) -> None:
        assert album_length((Edition(4), Edition(11))) == 11

    def test_a_deluxe_edition_longer_than_the_rest_counts(self) -> None:
        """Oliver's exception: short pressings, full deluxe edition."""
        editions = (Edition(4), Edition(4), Edition(14, deluxe=True))
        assert album_length(editions) == 14

    def test_a_deluxe_edition_shorter_than_the_rest_does_not(self) -> None:
        editions = (Edition(12), Edition(12), Edition(5, deluxe=True))
        assert album_length(editions) == 12

    def test_an_edition_with_no_track_list_says_nothing(self) -> None:
        assert album_length((Edition(0), Edition(0), Edition(9))) == 9

    def test_no_edition_stating_a_length_is_no_length(self) -> None:
        assert album_length((Edition(0),)) is None
        assert album_length(()) is None

    def test_an_edition_of_fewer_than_no_tracks_is_refused(self) -> None:
        with pytest.raises(ValueError):
            Edition(-1)


class TestTellingADeluxeEdition:
    """Measured on 2026-12-17: marked in the title or in the note, either case."""

    @pytest.mark.parametrize(
        ("title", "note"),
        [
            ("Taylor Swift (deluxe)", ""),
            ("Taylor Swift", "deluxe edition"),
            ("Fearless", "Deluxe Box Set"),
        ],
    )
    def test_marked_either_way(self, title: str, note: str) -> None:
        assert is_deluxe(title, note)

    def test_an_ordinary_edition_is_not(self) -> None:
        assert not is_deluxe("OK Computer", "1st press")


class TestLongEnough:
    def test_at_the_minimum_is_enough(self) -> None:
        assert long_enough(DEFAULT_FEWEST_TRACKS, DEFAULT_FEWEST_TRACKS)

    def test_below_it_is_not(self) -> None:
        assert not long_enough(DEFAULT_FEWEST_TRACKS - 1, DEFAULT_FEWEST_TRACKS)

    def test_an_unstated_length_is_left_out_while_there_is_a_minimum(self) -> None:
        """Oliver's second ruling of 2026-12-17."""
        assert not long_enough(None, DEFAULT_FEWEST_TRACKS)

    def test_unless_unstated_lengths_were_asked_for(self) -> None:
        assert long_enough(None, DEFAULT_FEWEST_TRACKS, unstated=True)

    def test_no_minimum_keeps_every_album(self) -> None:
        assert long_enough(None, ANY_LENGTH)
        assert long_enough(1, ANY_LENGTH)


class TestTheAlbumAndTheRun:
    def test_a_run_asks_for_ten_and_leaves_unstated_out_by_default(self) -> None:
        assert OWN_ALBUMS.fewest_tracks == DEFAULT_FEWEST_TRACKS
        assert not OWN_ALBUMS.unstated

    def test_the_run_judges_an_album_by_its_own_choices(self) -> None:
        short = ReleaseGroup(title="An EP", tracks=4)
        assert not OWN_ALBUMS.admits(short)
        assert Including(fewest_tracks=4).admits(short)
        unstated = ReleaseGroup(title="Unknown")
        assert not OWN_ALBUMS.admits(unstated)
        assert Including(unstated=True).admits(unstated)

    def test_an_ep_is_left_out_unless_eps_are_asked_for(self) -> None:
        """FR-D101: whatever its length, even with no minimum."""
        ep = ReleaseGroup(title="Long EP", tracks=DEFAULT_FEWEST_TRACKS, ep=True)
        assert not OWN_ALBUMS.eps
        assert not OWN_ALBUMS.admits(ep)
        assert not Including(fewest_tracks=ANY_LENGTH).admits(ep)
        assert Including(eps=True).admits(ep)

    def test_eps_asked_for_are_still_held_to_the_minimum(self) -> None:
        short = ReleaseGroup(title="Short EP", tracks=4, ep=True)
        assert not Including(eps=True).admits(short)

    def test_a_minimum_below_none_is_refused(self) -> None:
        with pytest.raises(ValueError):
            Including(fewest_tracks=ANY_LENGTH - 1)

    def test_an_album_of_no_tracks_is_refused(self) -> None:
        """No length is None, never nought: nought would read as a length."""
        with pytest.raises(ValueError):
            ReleaseGroup(title="Nothing", tracks=0)
