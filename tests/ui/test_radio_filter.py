"""Radio mode's Filter: the dialog, the narrowing and the button (RADIO.md 17).

Driven against a real window over a stand-in radio that answers lists and
pages it was handed, so nothing here reaches the directory.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication
from radio_support import StandInRadio, settled, station
from recording_player import RecordingPlayer
from tray_support import RememberingStore, build

from stellody.domain.narrowing import Narrowing
from stellody.domain.radio import Facet, FacetKind, StationQuery
from stellody.domain.radio_countries import flag_tiles
from stellody.domain.radio_filter import BITRATE_STEPS, StationFilter
from stellody.ui.radio_filtering import LIBRARY_FILTER_ENTRY, STATION_FILTER_ENTRY
from stellody.ui.radio_words import LISTS_UNREACHABLE, NONE_MATCH
from stellody.ui.station_filter_dialog import ANY
from stellody.ui.tray_metrics import FILTER_TOOLTIP, STATION_FILTER_TOOLTIP

GERMANY = next(country for country in flag_tiles() if country.code == "DE")
LISTS = {
    FacetKind.LANGUAGES: (Facet("german", 5), Facet("english", 9)),
    FacetKind.TAGS: (Facet("pop", 7), Facet("jazz", 3)),
    FacetKind.CODECS: (Facet("MP3", 8),),
}
JAZZ = StationFilter(genre="jazz", bitrate_min=BITRATE_STEPS[-1])


@pytest.fixture
def made(application: QApplication):
    """A window in Radio mode over a stand-in radio holding the lists."""
    radio = StandInRadio()
    radio.lists.update(LISTS)
    window = build(RememberingStore(), RecordingPlayer(), radio=radio)
    window.enter_radio()
    yield window, radio
    dialog = window._station_filter_dialog
    if dialog is not None:
        dialog.reject()
    settled(window)
    window.close()


def opened(window):
    """Press Filter and let the lists arrive; the dialog that opened."""
    window.open_filter()
    settled(window)
    return window._station_filter_dialog


def items(box) -> list[str]:
    return [box.itemText(row) for row in range(box.count())]


def choose(box, name: str) -> None:
    """Choose by the directory's own spelling, which is the item's data."""
    box.setCurrentIndex(box.findData(name))


class TestTheDialog:
    """FR-R66 and FR-R70."""

    def test_the_lists_are_the_directory_s_with_any_first(self, made) -> None:
        window, radio = made
        dialog = opened(window)
        assert dialog.isVisible()
        assert set(radio.facets_asked) == set(LISTS)
        assert items(dialog.language) == [ANY, "German", "English"]
        assert items(dialog.genre) == [ANY, "Pop", "Jazz"]
        assert items(dialog.codec) == [ANY, "MP3"]

    def test_names_show_capitalised_but_search_as_the_directory_spells_them(
        self, made
    ) -> None:
        window, _ = made
        dialog = opened(window)
        data = [dialog.language.itemData(row) for row in range(dialog.language.count())]
        assert data == ["", "german", "english"]
        choose(dialog.language, "english")
        assert dialog.language.currentText() == "English"
        assert dialog.chosen().language == "english"
        assert dialog.bitrate.count() == len(BITRATE_STEPS)
        assert dialog.bitrate.itemText(0) == ANY

    def test_it_opens_on_the_filter_in_force(self, made) -> None:
        window, _ = made
        window.use_station_filter(JAZZ)
        dialog = opened(window)
        assert dialog.chosen() == JAZZ
        assert dialog.genre.currentText() == "Jazz"

    def test_a_choice_no_longer_listed_is_kept(self, made) -> None:
        window, _ = made
        window.use_station_filter(StationFilter(genre="gone"))
        dialog = opened(window)
        assert dialog.genre.currentText() == "Gone"
        assert dialog.genre.currentData() == "gone"

    def test_filter_is_offered_only_for_a_change(self, made) -> None:
        window, _ = made
        dialog = opened(window)
        assert not dialog.controls.apply.isEnabled()
        choose(dialog.genre, "pop")
        assert dialog.controls.apply.isEnabled()
        choose(dialog.genre, "")
        assert not dialog.controls.apply.isEnabled()

    def test_clear_sets_every_choice_back_to_any(self, made) -> None:
        window, _ = made
        window.use_station_filter(JAZZ)
        dialog = opened(window)
        dialog.controls.clear.click()
        assert dialog.chosen().is_open

    def test_cancel_changes_nothing(self, made) -> None:
        window, _ = made
        dialog = opened(window)
        choose(dialog.genre, "pop")
        dialog.controls.cancel.click()
        assert window._station_filter.is_open

    def test_lists_out_of_reach_are_said_and_nothing_opens(self, made) -> None:
        window, radio = made
        radio.unreachable = "no route"
        window.open_filter()
        settled(window)
        assert window._station_filter_dialog is None
        assert window.statusBar().currentMessage() == LISTS_UNREACHABLE.format(
            reason="no route"
        )

    def test_a_second_press_while_fetching_asks_once(self, made) -> None:
        window, radio = made
        window.open_filter()
        window.open_filter()
        settled(window)
        assert len(radio.facets_asked) == len(LISTS)


class TestNarrowing:
    """FR-R67 and FR-R69."""

    def test_accepting_asks_for_the_country_shown_again(self, made) -> None:
        window, radio = made
        window.show_country(GERMANY)
        settled(window)
        dialog = opened(window)
        choose(dialog.genre, "jazz")
        dialog.controls.apply.click()
        settled(window)
        assert radio.asked[-1] == StationQuery(countrycode="DE", tags=("jazz",))

    def test_the_filter_narrows_every_country_until_cleared(self, made) -> None:
        window, radio = made
        window.use_station_filter(JAZZ)
        window.show_country(GERMANY)
        settled(window)
        assert radio.asked[-1] == JAZZ.applied_to(StationQuery(countrycode="DE"))
        window.use_station_filter(StationFilter())
        settled(window)
        assert radio.asked[-1] == StationQuery(countrycode="DE")

    def test_a_filter_chosen_with_no_country_asks_nothing(self, made) -> None:
        window, radio = made
        window.use_station_filter(JAZZ)
        settled(window)
        assert radio.asked == []

    def test_nothing_matching_names_the_filter(self, made) -> None:
        window, _ = made
        window.use_station_filter(JAZZ)
        window.show_country(GERMANY)
        settled(window)
        line = window.statusBar().currentMessage()
        assert line == NONE_MATCH.format(country=GERMANY.name, asked=JAZZ.worded())
        assert "Jazz" in line

    def test_a_station_found_is_shown(self, made) -> None:
        window, radio = made
        window.use_station_filter(JAZZ)
        radio.pages[("DE", 0)] = (station(1, "DE"),)
        window.show_country(GERMANY)
        settled(window)
        assert window._stations.stations() == (station(1, "DE"),)


class TestTheButton:
    """FR-R68."""

    def test_the_button_holds_down_and_names_the_filter(self, made) -> None:
        window, _ = made
        button = window._tray.filter_button
        assert button.isEnabled() and not button.isChecked()
        assert button.toolTip() == STATION_FILTER_TOOLTIP
        window.use_station_filter(JAZZ)
        assert button.isChecked()
        assert JAZZ.worded() in button.toolTip()
        assert "Jazz" in button.toolTip()

    def test_each_mode_keeps_its_own_filter(self, made) -> None:
        window, _ = made
        window.leave_radio()
        window._narrowing = Narrowing(wanted=("Rock",))
        window.show_filtering()
        window.enter_radio()
        button = window._tray.filter_button
        assert not button.isChecked()
        assert window._filter_action.text() == STATION_FILTER_ENTRY
        window.use_station_filter(JAZZ)
        window.leave_radio()
        assert button.isChecked()
        assert "Rock" in button.toolTip()
        assert window._filter_action.text() == LIBRARY_FILTER_ENTRY
        window._narrowing = Narrowing()
        window.show_filtering()
        assert button.toolTip() == FILTER_TOOLTIP
        window.enter_radio()
        assert button.isChecked()
