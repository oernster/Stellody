"""Moving between Player mode and Radio mode (RADIO.md section 14).

Driven against a real window over a recording player and a stand-in radio
player that records rather than connects, so nothing here reaches a station.
"""

from __future__ import annotations

import itertools

import pytest
from menu_support import entries
from PySide6.QtCore import QModelIndex
from PySide6.QtWidgets import QApplication
from radio_support import StandInRadio
from recording_player import RecordingPlayer
from tray_support import RememberingStore, build, laid_out

from stellody.domain.playback import PlaybackState
from stellody.domain.radio import Station
from stellody.domain.radio_countries import flag_tiles
from stellody.domain.streaming import StreamState
from stellody.ui import dialogs
from stellody.ui.covering import CoverSize
from stellody.ui.menu_mirrors import PAUSE_LABEL, PLAY_LABEL
from stellody.ui.mode_buttons import HIDE_FLAGS_TOOLTIP, SHOW_FLAGS_TOOLTIP
from stellody.ui.radio_mode import STOP_DISCOVERY_QUESTION
from stellody.ui.tray_metrics import PAUSE_TOOLTIP as PAUSE_TIP
from stellody.ui.tray_metrics import PLAY_TOOLTIP as PLAY_TIP
from stellody.ui.tray_parts import Rule

PHRASE = "Holst"
STATION = Station(uuid="", name="A station", url="http://station.example/live")
# What Radio mode hides from the menu bar along with the buttons (FR-R41).
HIDDEN_ENTRIES = {
    "Radio mode",
    "Choose music folder...",
    "Rescan",
    "Repair the library...",
    "Discover new music...",
    "Show unanswered artists...",
    "Search the library",
    "Album art",
    "List",
    "Exclusive output",
    "Shuffle",
    "Repeat",
    "Off",
    "Album",
    "One track",
    "Previous track",
    "Next track",
}
# What orders or opens the library, which is not on show (FR-R42).
LIBRARY_ENTRIES = ("Sort Z to A", "Expand all", "Collapse all")


@pytest.fixture
def made(application: QApplication):
    """A window over one album with a stand-in radio, closed afterwards.

    The third value is the radio's player, which is what these tests watch.
    """
    player = RecordingPlayer()
    radio = StandInRadio()
    window = build(RememberingStore(), player, radio=radio)
    yield window, player, radio.player
    window.close()


def _player_only(window):
    """What RADIO.md items 8, 12, 20 and 21 hide, named apart from the code."""
    tray, strip = window._tray, window._bottom_tray
    return (
        strip.choose_button,
        tray.search_button,
        tray.previous_button,
        tray.next_button,
        tray.discovery_bar,
        tray.discover_button,
        tray.unanswered_button,
        strip.rescan_button,
        strip.repair_button,
        strip.showing.view_button,
        strip.sound.exclusive_button,
        strip.shuffle_button,
        strip.repeat_button,
    )


class TestEntering:
    def test_it_stops_the_library(self, made) -> None:
        window, player, _ = made
        album_row = window._model.index(0, 0, QModelIndex())
        window._tree.setCurrentIndex(window._model.index(0, 0, album_row))
        window.toggle_playback()
        assert player.state is PlaybackState.PLAYING
        window.enter_radio()
        assert player.state is PlaybackState.STOPPED
        assert player.calls[-1] == "stop"

    def test_it_puts_the_flags_up(self, made) -> None:
        window, _, _ = made
        window.enter_radio()
        assert window.radio_mode
        assert window._mode_area.currentWidget() is window._radio_page
        assert window.showing_flags

    def test_it_wears_radio_modes_tray(self, made) -> None:
        window, _, _ = made
        modes = window._tray.modes
        assert not modes.radio_button.isHidden()
        assert modes.player_button.isHidden() and modes.world_button.isHidden()
        window.enter_radio()
        assert modes.radio_button.isHidden()
        assert not modes.player_button.isHidden()
        assert not modes.world_button.isHidden()


class _SearchRunning:
    """A discovery runner with a search in flight, recording its stop."""

    def __init__(self) -> None:
        self.running = True
        self.cancelled = 0

    def cancel(self) -> None:
        self.cancelled += 1
        self.running = False

    def wait(self) -> None:
        """Nothing to wait for: no thread was started."""


class TestADiscoverySearchRunning:
    """Radio mode hides discovery's bars and stop, so it asks first (FR-R71)."""

    def test_with_no_search_nothing_is_asked(self, made, monkeypatch) -> None:
        window, _, _ = made

        def never(*_asked) -> bool:
            raise AssertionError("there was nothing to ask about")

        monkeypatch.setattr(dialogs, "said_yes", never)
        window.enter_radio()
        assert window.radio_mode

    def test_no_keeps_player_mode_and_the_search(self, made, monkeypatch) -> None:
        window, _, _ = made
        runner = _SearchRunning()
        window._discovery_runner = runner
        asked: list[str] = []
        monkeypatch.setattr(
            dialogs, "said_yes", lambda _parent, _title, text: asked.append(text)
        )
        window.enter_radio()
        assert asked == [STOP_DISCOVERY_QUESTION]
        assert not window.radio_mode
        assert window._mode_area.currentWidget() is window._library_page
        assert runner.cancelled == 0

    def test_yes_stops_the_search_then_switches(self, made, monkeypatch) -> None:
        window, _, _ = made
        runner = _SearchRunning()
        window._discovery_runner = runner
        monkeypatch.setattr(dialogs, "said_yes", lambda *_asked: True)
        window.enter_radio()
        assert runner.cancelled == 1
        assert window.radio_mode


class TestLeaving:
    def test_it_stops_the_station(self, made) -> None:
        window, _, radio = made
        window.enter_radio()
        window.leave_radio()
        assert radio.stops == 1
        assert not window.radio_mode
        assert window._mode_area.currentWidget() is window._library_page

    def test_the_library_comes_back_as_it_was_left(self, made) -> None:
        window, _, _ = made
        window.show_covers(True)
        album_row = window._model.index(0, 0, QModelIndex())
        window.open_album_at(album_row)
        window._tray.set_searching(True)
        window._tray.search_box.setText(PHRASE)
        was_open = window.pane_state()
        window.enter_radio()
        assert window._tray.search_box.isHidden()
        window.leave_radio()
        assert window.showing_covers
        assert window.pane_state() == was_open
        assert window._tray.searching
        assert window._tray.search_box.text() == PHRASE

    def test_a_closed_search_stays_closed(self, made) -> None:
        window, _, _ = made
        window.enter_radio()
        window.leave_radio()
        assert not window._tray.searching


def test_the_window_opens_in_player_mode(made) -> None:
    """Nothing about the mode is written down, so a launch has nothing to read."""
    window, _, _ = made
    assert not window.radio_mode
    before = dict(window._settings.settings)
    window.enter_radio()
    window.leave_radio()
    assert window._settings.settings == before


class TestWhatIsShown:
    def test_radio_mode_hides_what_it_cannot_use(self, made) -> None:
        window, _, _ = made
        assert not any(widget.isHidden() for widget in _player_only(window))
        window.enter_radio()
        assert all(widget.isHidden() for widget in _player_only(window))
        window.leave_radio()
        assert not any(widget.isHidden() for widget in _player_only(window))

    @pytest.mark.parametrize("strip", ["_tray", "_bottom_tray"])
    def test_no_rule_is_left_with_nothing_to_divide(self, made, strip) -> None:
        window, _, _ = made
        window.enter_radio()
        shown = [
            widget
            for widget in laid_out(getattr(window, strip).layout())
            if not widget.isHidden()
        ]
        rules = [isinstance(widget, Rule) for widget in shown]
        assert not rules[0] and not rules[-1]
        assert not any(a and b for a, b in itertools.pairwise(rules))


def test_the_menu_offers_what_radio_mode_can_do(made) -> None:
    window, _, _ = made
    window.enter_radio()
    offered = entries(window)
    assert not HIDDEN_ENTRIES & set(offered)
    assert offered["Player mode"]
    # Shown but disabled until a country has been chosen (FR-R74).
    assert "Countries" in offered and not offered["Countries"]
    assert not any(offered[label] for label in LIBRARY_ENTRIES)
    window.leave_radio()
    offered = entries(window)
    assert offered["Radio mode"]
    assert "Player mode" not in offered and "Countries" not in offered
    assert offered["Sort Z to A"]


class TestFlags:
    def test_every_country_then_each_one_by_name(self, made) -> None:
        window, _, _ = made
        grid = window._flags
        names = [grid.model().index(row, 0).data() for row in range(len(flag_tiles()))]
        codes = [grid.code_at(grid.model().index(row, 0)) for row in range(len(names))]
        assert names == [country.name for country in flag_tiles()]
        assert codes == [country.code for country in flag_tiles()]
        assert grid.model().rowCount() == len(flag_tiles())

    def test_off_the_tiles_there_is_no_code(self, made) -> None:
        window, _, _ = made
        assert window._flags.code_at(QModelIndex()) is None

    def test_the_world_puts_them_away_and_back(self, made) -> None:
        window, _, _ = made
        world = window._tray.modes.world_button
        window.enter_radio()
        assert world.toolTip() == HIDE_FLAGS_TOOLTIP
        assert window._countries_action.isChecked()
        window.toggle_flags()
        assert not window.showing_flags
        assert world.toolTip() == SHOW_FLAGS_TOOLTIP
        assert not window._countries_action.isChecked()
        window.toggle_flags()
        assert window.showing_flags

    def test_the_flags_follow_the_art_size(self, made) -> None:
        window, _, _ = made
        window.show_cover_size_choice(CoverSize.LARGE)
        assert window._flags.iconSize().width() == int(CoverSize.LARGE)

    def test_each_flag_is_read_once_it_is_shown(self, made) -> None:
        window, _, _ = made
        window.show_cover_size_choice(CoverSize.MEDIUM)
        window.show()
        window.enter_radio()
        grid = window._flags
        assert grid.drawn_px == int(CoverSize.MEDIUM)
        icons = [grid.model().item(row).icon() for row in range(len(flag_tiles()))]
        assert not any(icon.isNull() for icon in icons)
        window.show_cover_size_choice(CoverSize.EXTRA_LARGE)
        assert grid.drawn_px == int(CoverSize.EXTRA_LARGE)


class TestTransport:
    def test_with_no_station_there_is_nothing_to_offer(self, made) -> None:
        window, _, _ = made
        window.enter_radio()
        assert not window._tray.play_button.isEnabled()
        assert not window._tray.stop_button.isEnabled()

    def test_stop_stops_a_connected_station(self, made) -> None:
        window, _, radio = made
        window.enter_radio()
        radio.station, radio.state = STATION, StreamState.LIVE
        window._show_transport()
        assert window._tray.stop_button.isEnabled()
        assert not window._tray.play_button.isEnabled()
        window.stop_playback()
        assert radio.stops == 1
        assert not window._tray.stop_button.isEnabled()

    def test_a_live_station_locks_out_play_never_pause(self, made) -> None:
        """A station cannot be paused, so the button never says Pause.

        The library and the radio share one engine, so the library's transport
        reads playing while a station is heard; the button is held at Play.
        """
        window, player, radio = made
        window.enter_radio()
        player.state = PlaybackState.PLAYING
        radio.station, radio.state = STATION, StreamState.LIVE
        window._show_transport()
        button = window._tray.play_button
        assert not button.isEnabled()
        assert button.toolTip() == PLAY_TIP
        window._show_mirrored_state()
        assert window._play_action.text() == PLAY_LABEL
        assert not window._play_action.isEnabled()

    def test_the_library_s_pause_returns_with_player_mode(self, made) -> None:
        window, player, _ = made
        window.enter_radio()
        player.state = PlaybackState.PLAYING
        window.leave_radio()
        window._show_transport()
        assert window._tray.play_button.toolTip() == PAUSE_TIP
        window._show_mirrored_state()
        assert window._play_action.text() == PAUSE_LABEL

    def test_play_is_offered_for_a_station_in_hand(self, made) -> None:
        window, _, radio = made
        radio.station = STATION
        window.enter_radio()
        assert window._tray.play_button.isEnabled()

    def test_a_window_with_no_radio_still_switches(self, application) -> None:
        window = build(RememberingStore(), RecordingPlayer())
        window.enter_radio()
        window.stop_playback()
        assert not window._tray.stop_button.isEnabled()
        window.leave_radio()
        assert not window.radio_mode
        window.close()
