"""FR-D100: the Discover dialog asks the fewest tracks and about unstated
lengths, remembers both and hands both to the run."""

from __future__ import annotations

from discovery_wiring_support import Settings
from PySide6.QtWidgets import QLabel

from stellody.domain.album_length import ANY_LENGTH, DEFAULT_FEWEST_TRACKS
from stellody.domain.genres import GENRES
from stellody.domain.including import OWN_ALBUMS, Including
from stellody.domain.release_years import ANY_YEAR
from stellody.domain.taste import TasteProfile
from stellody.ui.discovery_choices import (
    EPS_NOTED,
    included_from,
    remember_including,
    widened_by,
)
from stellody.ui.discovery_dialog import DiscoveryDialog
from stellody.ui.fewest_field import FEWEST_LABEL, MOST_TRACKS, FewestField
from stellody.ui.include_box import EPS_LABEL, UNSTATED_LABEL
from stellody.ui.settings_keys import SETTING_DISCOVER_FEWEST_TRACKS
from stellody.ui.taste_store import TasteStore


class TestTheDialog:
    def test_it_opens_asking_for_ten_with_unstated_lengths_left_out(self) -> None:
        dialog = DiscoveryDialog()
        assert dialog.fewest.field.text() == str(DEFAULT_FEWEST_TRACKS)
        assert dialog.include_box.unstated.text() == UNSTATED_LABEL
        assert not dialog.include_box.unstated.isChecked()
        assert dialog.including() == OWN_ALBUMS

    def test_the_run_is_handed_both(self) -> None:
        runs: list[Including] = []
        dialog = DiscoveryDialog(
            start=lambda _genres, chosen, _years: runs.append(chosen)
        )
        dialog.grid.boxes[GENRES[0]].setChecked(True)
        dialog.fewest.field.setText("6")
        dialog.include_box.unstated.setChecked(True)
        dialog.find_button.click()
        assert runs == [Including(fewest_tracks=6, unstated=True)]

    def test_each_change_is_remembered_as_it_is_made(self) -> None:
        kept: list[Including] = []
        dialog = DiscoveryDialog(remember=kept.append)
        dialog.fewest.field.setText("")
        assert kept[-1].fewest_tracks == ANY_LENGTH
        dialog.include_box.unstated.setChecked(True)
        assert kept[-1].unstated


class TestTheField:
    def test_it_is_labelled(self) -> None:
        field = FewestField(DEFAULT_FEWEST_TRACKS)
        assert [label.text() for label in field.findChildren(QLabel)] == [FEWEST_LABEL]

    def test_empty_and_nought_are_no_minimum(self) -> None:
        field = FewestField(DEFAULT_FEWEST_TRACKS)
        field.field.setText("")
        assert field.fewest() == ANY_LENGTH
        field.field.setText("0")
        assert field.fewest() == ANY_LENGTH

    def test_no_minimum_shows_as_empty(self) -> None:
        assert FewestField(ANY_LENGTH).field.text() == ""

    def test_it_takes_no_more_than_two_digits(self) -> None:
        field = FewestField(DEFAULT_FEWEST_TRACKS)
        field.field.setText("")
        field.field.insert("1234")
        assert field.fewest() <= MOST_TRACKS


class TestRemembering:
    def test_both_come_back_as_left(self) -> None:
        settings = Settings()
        remember_including(settings, Including(fewest_tracks=7, unstated=True))
        assert included_from(settings) == Including(fewest_tracks=7, unstated=True)

    def test_nothing_kept_reads_as_the_defaults(self) -> None:
        assert included_from(Settings()) == OWN_ALBUMS

    def test_a_minimum_that_is_no_number_reads_as_the_default(self) -> None:
        settings = Settings()
        for written in ("ten", "-1", str(MOST_TRACKS + 1)):
            settings.set_setting(SETTING_DISCOVER_FEWEST_TRACKS, written)
            assert included_from(settings).fewest_tracks == DEFAULT_FEWEST_TRACKS

    def test_a_taste_profile_keeps_and_puts_back_both(self) -> None:
        settings = Settings()
        chosen = Including(fewest_tracks=5, unstated=True)
        TasteStore(settings).keep(
            (TasteProfile("Short", (GENRES[0],), chosen, ANY_YEAR),)
        )
        (profile,) = TasteStore(settings).profiles()
        assert profile.including == chosen
        dialog = DiscoveryDialog()
        dialog._put_back(profile)
        assert dialog.including() == chosen


class TestTheEpsBox:
    """FR-D101: EPs are left out unless their box is ticked."""

    def test_it_opens_unticked_and_its_tick_reaches_the_run(self) -> None:
        runs: list[Including] = []
        dialog = DiscoveryDialog(start=lambda _g, including, _y: runs.append(including))
        assert dialog.include_box.eps.text() == EPS_LABEL
        assert not dialog.include_box.eps.isChecked()
        dialog.grid.boxes[GENRES[0]].setChecked(True)
        dialog.include_box.eps.setChecked(True)
        dialog.find_button.click()
        assert runs[-1].eps

    def test_it_is_remembered_and_kept_in_a_profile(self) -> None:
        settings = Settings()
        assert not included_from(settings).eps
        remember_including(settings, Including(eps=True))
        assert included_from(settings).eps
        TasteStore(settings).keep(
            (TasteProfile("EPs", (GENRES[0],), Including(eps=True), ANY_YEAR),)
        )
        (profile,) = TasteStore(settings).profiles()
        assert profile.including.eps
        dialog = DiscoveryDialog()
        dialog._put_back(profile)
        assert dialog.include_box.eps.isChecked()

    def test_the_diary_line_says_eps_were_offered(self) -> None:
        assert EPS_NOTED in widened_by(Including(eps=True))
        assert EPS_NOTED not in widened_by(OWN_ALBUMS)
