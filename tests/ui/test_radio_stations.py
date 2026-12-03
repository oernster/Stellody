"""A country's stations: finding, drawing and playing them (RADIO.md 15).

Driven against a real window over a stand-in radio that answers pages it was
handed, so nothing here reaches the directory or a station.
"""

from __future__ import annotations

import threading

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from radio_support import StandInRadio, full_page, settled, station
from recording_player import RecordingPlayer
from tray_support import RememberingStore, build

from stellody.domain.radio import PAGE_SIZE, StationQuery
from stellody.domain.radio_countries import flag_tiles
from stellody.domain.streaming import StreamState
from stellody.shared import resources
from stellody.ui.radio_words import CONNECTING, NONE_FOUND, UNREACHABLE
from stellody.ui.theme import palette_for

BRITAIN = next(country for country in flag_tiles() if country.code == "GB")
GERMANY = next(country for country in flag_tiles() if country.code == "DE")
REFUSAL = "Station 1 did not start: it did not answer in time"


@pytest.fixture
def made(application: QApplication):
    """A window in Radio mode over a stand-in radio, closed afterwards."""
    radio = StandInRadio()
    window = build(RememberingStore(), RecordingPlayer(), radio=radio)
    window.enter_radio()
    yield window, radio
    settled(window)
    window.close()


def choose(window, country) -> None:
    """Choose a country's flag, as Enter or a double click on it does."""
    row = flag_tiles().index(country)
    window._country_chosen(window._flags.model().index(row, 0))


def shown(window) -> tuple:
    return window._stations.stations()


class TestChoosingACountry:
    def test_a_flag_shows_its_stations(self, made) -> None:
        window, radio = made
        radio.pages[("GB", 0)] = (station(1), station(2))
        choose(window, BRITAIN)
        settled(window)
        assert not window.showing_flags
        assert shown(window) == (station(1), station(2))
        assert radio.asked == [StationQuery(countrycode="GB")]

    def test_the_country_chosen_last_wins(self, made) -> None:
        window, radio = made
        radio.pages[("GB", 0)] = (station(1),)
        radio.pages[("DE", 0)] = (station(2, "DE"),)
        choose(window, BRITAIN)
        assert window._searching.running
        choose(window, GERMANY)
        settled(window)
        assert shown(window) == (station(2, "DE"),)
        assert [query.countrycode for query in radio.asked] == ["GB", "DE"]

    def test_nothing_found_is_said(self, made) -> None:
        window, _ = made
        choose(window, BRITAIN)
        settled(window)
        expected = NONE_FOUND.format(country=BRITAIN.name)
        assert window.statusBar().currentMessage() == expected

    def test_an_unreachable_directory_is_said(self, made) -> None:
        window, radio = made
        radio.unreachable = "no route to any mirror"
        choose(window, BRITAIN)
        settled(window)
        expected = UNREACHABLE.format(reason=radio.unreachable)
        assert window.statusBar().currentMessage() == expected


class TestPaging:
    def test_a_full_page_offers_the_next(self, made) -> None:
        window, radio = made
        radio.pages[("GB", 0)] = full_page("GB")
        radio.pages[("GB", PAGE_SIZE)] = (station(PAGE_SIZE),)
        choose(window, BRITAIN)
        settled(window)
        window._more_stations()
        settled(window)
        assert radio.asked[-1].offset == PAGE_SIZE
        assert len(shown(window)) == PAGE_SIZE + 1

    def test_a_short_page_is_the_last(self, made) -> None:
        window, radio = made
        radio.pages[("GB", 0)] = (station(1),)
        choose(window, BRITAIN)
        settled(window)
        window._more_stations()
        settled(window)
        assert len(radio.asked) == 1

    def test_scrolling_to_the_end_asks_for_more(self, made) -> None:
        window, radio = made
        radio.pages[("GB", 0)] = full_page("GB")
        window.show()
        choose(window, BRITAIN)
        settled(window)
        bar = window._stations.verticalScrollBar()
        assert bar.maximum() > 0, "a full page scrolls"
        bar.setValue(bar.maximum())
        settled(window)
        assert radio.asked[-1].offset == PAGE_SIZE


class TestLogos:
    def test_a_logo_replaces_the_initials_once_held(self, made) -> None:
        window, radio = made
        logo = resources.radio_mode_icon_path()
        radio.logos[station(1).uuid] = logo
        radio.pages[("GB", 0)] = (station(1), station(2))
        choose(window, BRITAIN)
        settled(window)
        assert window._station_pictures.logos == {station(1).uuid: logo}

    def test_initials_follow_the_appearance(self, made) -> None:
        window, _ = made
        window.toggle_theme()
        assert window._station_pictures.palette == palette_for(window.theme_mode)
        window.toggle_theme()
        assert window._station_pictures.palette == palette_for(window.theme_mode)


class TestPlaying:
    def _choose_the_first(self, window, radio) -> None:
        radio.pages[("GB", 0)] = (station(1), station(2))
        choose(window, BRITAIN)
        settled(window)

    def test_a_chosen_station_connects_then_plays(self, made) -> None:
        window, radio = made
        self._choose_the_first(window, radio)
        window._station_chosen(window._stations.model().index(0, 0))
        assert window._now_playing.text() == CONNECTING.format(name="Station 1")
        settled(window)
        assert radio.player.plays == [station(1)]
        assert window._now_playing.text() == "Playing: Station 1"
        assert window._tray.stop_button.isEnabled()

    def test_play_starts_the_highlighted_station(self, made) -> None:
        window, radio = made
        self._choose_the_first(window, radio)
        window._stations.setCurrentIndex(window._stations.model().index(1, 0))
        window._show_transport()
        assert window._tray.play_button.isEnabled()
        window.toggle_playback()
        settled(window)
        assert radio.player.plays == [station(2)]

    def test_a_refusal_is_said(self, made) -> None:
        window, radio = made
        self._choose_the_first(window, radio)
        radio.player.refusal = REFUSAL
        window.play_station(station(1))
        settled(window)
        assert window.statusBar().currentMessage() == REFUSAL
        assert not window.radio_live()

    def test_a_stop_while_connecting_holds(self, made) -> None:
        """Stop lands while `play` is still waiting; the station must not stay."""
        window, radio = made
        radio.player.connecting = threading.Event()
        window.play_station(station(1))
        window.stop_playback()
        radio.player.connecting.set()
        settled(window)
        assert radio.player.plays == [station(1)]
        assert radio.player.state is StreamState.STOPPED

    def test_a_station_connecting_is_an_errand_in_flight(self, made) -> None:
        """What the way out reads to decide how to leave (`left_with`)."""
        window, radio = made
        assert not window.radio_errands_in_flight
        radio.player.connecting = threading.Event()
        window.play_station(station(1))
        assert window.radio_errands_in_flight
        radio.player.connecting.set()
        settled(window)
        assert not window.radio_errands_in_flight

    def test_leaving_while_connecting_holds(self, made) -> None:
        window, radio = made
        radio.player.connecting = threading.Event()
        window.play_station(station(1))
        window.leave_radio()
        radio.player.connecting.set()
        settled(window)
        assert radio.player.state is StreamState.STOPPED


class TestSpace:
    def test_space_plays_then_stops_the_station_in_hand(self, made) -> None:
        window, radio = made
        radio.pages[("GB", 0)] = (station(1),)
        window.show()
        choose(window, BRITAIN)
        settled(window)
        grid = window._stations
        grid.setCurrentIndex(grid.model().index(0, 0))
        grid.setFocus()
        assert window._space.choose(grid) is True
        settled(window)
        assert radio.player.plays == [station(1)]
        # The station view hides the grid, so the keyboard goes to Stop, where
        # Space stops it, then back to the grid it came from (FR-R79).
        stop = window._tray.stop_button
        assert stop.hasFocus()
        QTest.keyClick(stop, Qt.Key.Key_Space)
        assert radio.player.state is StreamState.STOPPED
        assert grid.hasFocus()

    def test_player_mode_keeps_space_for_choosing(self, made) -> None:
        window, _ = made
        window.leave_radio()
        assert window.space_in_radio() is False
