"""A station that keeps failing to start is marked, never hidden (FR-R34).

Driven against a real window over a stand-in radio whose player can refuse a
start or a move, with the real radio library over a store held in memory, so
what is marked is what the library decides.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication
from radio_support import StandInRadio, settled, station
from recording_player import RecordingPlayer
from tray_support import RememberingStore, build

from stellody.domain.radio_countries import flag_tiles
from stellody.domain.radio_library import OFFLINE_AFTER_FAILURES
from stellody.ui.station_model import NO_TIP, OFFLINE_TOOLTIP

BRITAIN = next(country for country in flag_tiles() if country.code == "GB")
REFUSAL = "Station 1 did not start: it did not answer in time"


@pytest.fixture
def made(application: QApplication):
    """A window in Radio mode showing two British stations, closed afterwards."""
    radio = StandInRadio()
    window = build(RememberingStore(), RecordingPlayer(), radio=radio)
    window.enter_radio()
    radio.pages[("GB", 0)] = (station(1), station(2))
    window._country_chosen(window._flags.model().index(flag_tiles().index(BRITAIN), 0))
    settled(window)
    yield window, radio
    settled(window)
    window.close()


def _tip(window, number: int) -> str:
    """What the grid's tile for station `number` says when pointed at."""
    row = window._stations.tiles.row_of(station(number).uuid)
    return window._stations.tiles.item(row).toolTip()


def _fail(window, radio, times: int) -> None:
    """Have station 1 refuse to start `times` times."""
    radio.player.refusal = REFUSAL
    for _ in range(times):
        window.play_station(station(1))
        settled(window)


class TestTheMark:
    def test_a_station_that_keeps_failing_is_marked(self, made) -> None:
        window, radio = made
        _fail(window, radio, OFFLINE_AFTER_FAILURES)
        assert radio.library.may_be_offline(station(1).uuid)
        assert _tip(window, 1) == OFFLINE_TOOLTIP
        assert _tip(window, 2) == NO_TIP, "only the one that failed"
        assert window._stations.tiles.row_of(station(1).uuid) is not None, "kept"

    def test_one_failure_short_marks_nothing(self, made) -> None:
        window, radio = made
        _fail(window, radio, OFFLINE_AFTER_FAILURES - 1)
        assert _tip(window, 1) == NO_TIP

    def test_a_start_clears_the_mark(self, made) -> None:
        window, radio = made
        _fail(window, radio, OFFLINE_AFTER_FAILURES)
        radio.player.refusal = ""
        window.play_station(station(1))
        settled(window)
        assert not radio.library.may_be_offline(station(1).uuid)
        assert _tip(window, 1) == NO_TIP

    def test_the_sidebar_carries_the_mark_too(self, made) -> None:
        window, radio = made
        radio.library.add_favourite(station(1))
        _fail(window, radio, OFFLINE_AFTER_FAILURES)
        window.show_sidebar()
        favourites = window._sidebar.favourites.lines
        row = favourites.row_of(station(1).uuid)
        assert favourites.item(row).toolTip() == OFFLINE_TOOLTIP

    def test_the_mark_dims_the_picture(self, made) -> None:
        """Faint, so the mark is seen without pointing at the station."""
        window, radio = made
        before = window._stations.tiles.item(0).icon().pixmap(32).toImage()
        _fail(window, radio, OFFLINE_AFTER_FAILURES)
        after = window._stations.tiles.item(0).icon().pixmap(32).toImage()
        middle = (before.width() // 2, before.height() // 2)
        assert after.pixelColor(*middle).alpha() < before.pixelColor(*middle).alpha()


class TestWhatCounts:
    def test_a_refused_move_to_another_device_is_not_a_failure(self, made) -> None:
        """The device failed there, not the station."""
        window, radio = made
        window.play_station(station(1))
        settled(window)
        radio.player.refusal = REFUSAL
        for _ in range(OFFLINE_AFTER_FAILURES):
            window.follow_output()
            settled(window)
        assert not radio.library.may_be_offline(station(1).uuid)
