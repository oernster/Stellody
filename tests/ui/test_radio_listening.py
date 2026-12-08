"""The station playing, as Radio mode shows it (RADIO.md section 18).

Driven against a real window over a recording player and a stand-in radio
that records rather than connects, so nothing here reaches a station.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication
from radio_support import StandInRadio, full_page, settled
from recording_player import RecordingPlayer
from tray_support import RememberingStore, build

from stellody.domain.playback import PlaybackPosition
from stellody.domain.radio import Station
from stellody.domain.radio_countries import FLAGGED_COUNTRIES
from stellody.domain.streaming import now_playing_from
from stellody.ui import radio_listening
from stellody.ui.now_playing import GO_TO_PLAYING_LABEL
from stellody.ui.position_bar import NO_POSITION_TEXT, NO_TIME_TEXT
from stellody.ui.radio_listening import GO_TO_STATION_LABEL, HOMEPAGE_REFUSED
from stellody.ui.radio_stations import DEVICE_WENT_MESSAGE

RATE = 44_100
HEARD_S = 30
# FR-R78's worked example: thirty seconds heard at 44.1 kHz.
HEARD = PlaybackPosition(
    frame=RATE * HEARD_S, frame_count=RATE * HEARD_S, sample_rate=RATE
)
HEARD_TEXT = "0:30"
HOMEPAGE = "https://jazz.example/"
JAZZ = Station(
    uuid="96062a7b-0601-11e8-ae97-52543be04c81",
    name="Jazz FM",
    url="http://jazz.example/s.pls",
    homepage=HOMEPAGE,
    countrycode="GB",
    language="english",
    tags=("jazz",),
    codec="MP3",
    bitrate=128,
)
SAID = "Some Artist - Night Train"
SAID_LINE = "Night Train, Some Artist"


@pytest.fixture
def made(application: QApplication):
    """A window in Radio mode over a stand-in radio, closed afterwards."""
    player = RecordingPlayer()
    radio = StandInRadio()
    window = build(RememberingStore(), player, radio=radio)
    window.enter_radio()
    yield window, player, radio
    window.close()


def _play(window, station: Station = JAZZ) -> None:
    """Start a station and let it connect."""
    window.play_station(station)
    settled(window)


class TestTheClock:
    """FR-R78: the time heard, never a place along a groove."""

    def test_thirty_seconds_heard_reads_as_such(self, made) -> None:
        window, player, _ = made
        player.reported = HEARD
        window._show_transport()
        bar = window._position_bar
        assert bar.clock.text() == HEARD_TEXT
        assert not bar.slider.isEnabled()
        assert bar.slider.value() == 0

    def test_with_nothing_heard_it_reads_zero(self, made) -> None:
        window, _, _ = made
        window._show_transport()
        assert window._position_bar.clock.text() == NO_TIME_TEXT

    def test_player_mode_shows_a_place_again(self, made) -> None:
        window, _, _ = made
        window.leave_radio()
        assert window._position_bar.clock.text() == NO_POSITION_TEXT


@pytest.fixture
def covered(application: QApplication):
    """A window showing sleeves, so the size button is live, then in Radio mode."""
    window = build(RememberingStore(), RecordingPlayer(), radio=StandInRadio())
    window._bottom_tray.showing.view_button.click()
    assert window.showing_covers
    window.enter_radio()
    yield window
    window.close()


def _sizing(window) -> bool:
    return window._bottom_tray.showing.size_button.isEnabled()


class TestTheSizeButton:
    """FR-R82: art sizes mean nothing while one station fills the area.

    Reported by Oliver on 2026-12-08: pressing it there froze the window. The
    freeze did not reproduce offscreen; the button is held there regardless,
    since it has nothing to size.
    """

    def test_it_sizes_the_flags(self, covered) -> None:
        assert _sizing(covered)

    def test_it_is_held_while_a_station_fills_the_area(self, covered) -> None:
        _play(covered)
        assert covered.showing_station
        assert not _sizing(covered)

    def test_stop_lets_it_go(self, covered) -> None:
        _play(covered)
        covered.stop_station()
        assert not covered.showing_station
        assert _sizing(covered)

    def test_the_globe_lets_it_go(self, covered) -> None:
        _play(covered)
        covered.show_flags(True)
        assert _sizing(covered)

    def test_player_mode_lets_it_go(self, covered) -> None:
        _play(covered)
        covered.leave_radio()
        assert _sizing(covered)

    def test_the_list_still_holds_it(self, covered) -> None:
        """Held for the station view, never released over the list."""
        covered.leave_radio()
        covered._bottom_tray.showing.view_button.click()
        assert not _sizing(covered)


def _device_gone(window, radio) -> None:
    """A station playing, then its device gone, as the engine tells it."""
    _play(window)
    radio.player.device_lost = True
    window.device_lost.emit()
    QApplication.processEvents()


class TestALostDevice:
    """FR-R83: the device going leaves the station ready to play again.

    Reported by Oliver on 2026-12-08: with the device unplugged the station
    still read as playing, so Play was locked out; replaying took a Stop (or
    the globe and back).
    """

    def test_play_is_offered(self, made) -> None:
        window, _, radio = made
        _device_gone(window, radio)
        assert not window.radio_live()
        assert window._tray.play_button.isEnabled()

    def test_the_station_stays_in_view(self, made) -> None:
        window, _, radio = made
        _device_gone(window, radio)
        assert window.showing_station

    def test_it_is_said(self, made) -> None:
        window, _, radio = made
        _device_gone(window, radio)
        assert window.statusBar().currentMessage() == DEVICE_WENT_MESSAGE

    def test_one_press_plays_it_again(self, made) -> None:
        window, _, radio = made
        _device_gone(window, radio)
        radio.player.device_lost = False
        window.press_radio_play()
        settled(window)
        assert radio.player.plays == [JAZZ, JAZZ]
        assert window.radio_live()

    def test_a_station_still_heard_is_left_alone(self, made) -> None:
        """Told of a device going when it was another's: nothing changes."""
        window, _, radio = made
        _play(window)
        window.device_lost.emit()
        QApplication.processEvents()
        assert window.radio_live()
        assert radio.player.stops == 0


class TestTheView:
    """FR-R79 and FR-R80: the station playing fills the area."""

    def test_a_station_started_fills_the_area(self, made) -> None:
        window, _, _ = made
        _play(window)
        assert window.showing_station
        assert window._tray.modes.world_button.isEnabled()
        assert not window._countries_action.isChecked()

    def test_its_lines_are_its_details(self, made) -> None:
        window, _, radio = made
        _play(window)
        radio.player.now_playing = now_playing_from(SAID)
        window.show_now_playing()
        shown = window._station_view.lines_shown()
        assert shown[0] == JAZZ.name
        assert SAID_LINE in shown

    def test_the_picture_is_drawn(self, made) -> None:
        window, _, _ = made
        _play(window)
        assert not window._station_view.picture.pixmap().isNull()

    def test_the_globe_goes_to_the_flags(self, made) -> None:
        window, _, _ = made
        _play(window)
        window.toggle_flags()
        assert window.showing_flags

    def test_stop_puts_back_the_flags_it_replaced(self, made) -> None:
        window, _, _ = made
        _play(window)
        window.stop_playback()
        assert window.showing_flags

    def test_stop_puts_back_the_stations_it_replaced(self, made) -> None:
        window, _, radio = made
        country = FLAGGED_COUNTRIES[0]
        radio.pages[(country.code, 0)] = full_page(country.code)
        window.show_country(country)
        settled(window)
        _play(window)
        window.stop_playback()
        assert window._radio_area.currentWidget() is window._stations_page

    def test_the_foot_line_brings_it_back(self, made) -> None:
        window, _, _ = made
        _play(window)
        window.toggle_flags()
        window._now_playing.clicked.emit()
        assert window.showing_station

    def test_go_to_playing_brings_it_back(self, made) -> None:
        window, _, _ = made
        _play(window)
        window.toggle_flags()
        action = window.go_to_playing_action
        assert action.text() == GO_TO_STATION_LABEL
        assert action.isEnabled()
        action.trigger()
        assert window.showing_station

    def test_player_mode_names_the_album_again(self, made) -> None:
        window, _, _ = made
        window.leave_radio()
        assert window.go_to_playing_action.text() == GO_TO_PLAYING_LABEL

    def test_the_homepage_opens_in_the_browser(self, made, monkeypatch) -> None:
        window, _, _ = made
        opened: list[str] = []
        monkeypatch.setattr(
            radio_listening, "open_externally", lambda link: opened.append(link) or True
        )
        _play(window)
        homepage = window._station_view.homepage
        assert not homepage.isHidden()
        homepage.linkActivated.emit(HOMEPAGE)
        assert opened == [HOMEPAGE]

    def test_a_refused_homepage_is_said(self, made, monkeypatch) -> None:
        window, _, _ = made
        monkeypatch.setattr(radio_listening, "open_externally", lambda _link: False)
        _play(window)
        window._station_view.homepage.linkActivated.emit(HOMEPAGE)
        said = window.statusBar().currentMessage()
        assert said == HOMEPAGE_REFUSED.format(address=HOMEPAGE)
