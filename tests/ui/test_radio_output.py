"""A station follows the output device as the library does (RADIO.md FR-R73).

The engine takes a device only for the stream it opens next, so a station
already playing stayed on the old device until another was played (read from
`infrastructure/audio.py`, `use_device`). These drive the real window over the
stand-in radio and a stand-in device list; no sound device is touched.
"""

from __future__ import annotations

import threading

import pytest
from output_support import FOCUSRITE, LISTED, SPEAKERS, Devices, chose
from radio_support import StandInRadio, settled, station
from recording_player import RecordingPlayer
from tray_support import RememberingStore, build

from stellody.domain.outputs import OutputChoice
from stellody.domain.streaming import StreamState


@pytest.fixture
def made(application):
    """A window in Radio mode with a station playing; closed afterwards."""
    radio = StandInRadio()
    devices = Devices()
    window = build(RememberingStore(), RecordingPlayer(), radio=radio)
    window.start_choosing_outputs(devices)
    window.enter_radio()
    window.play_station(station(1))
    settled(window)
    assert radio.player.state is StreamState.LIVE
    yield window, radio.player, devices
    window.close()


def test_a_chosen_device_takes_the_station(made) -> None:
    window, player, _ = made
    window.choose_output(chose(FOCUSRITE))
    settled(window)
    assert player.moved == [station(1)]
    assert player.plays == [station(1)], "a move is not a second play"


def test_choosing_the_device_in_use_moves_nothing(made) -> None:
    window, player, _ = made
    window.choose_output(chose(FOCUSRITE))
    settled(window)
    window.choose_output(chose(FOCUSRITE))
    settled(window)
    assert player.moved == [station(1)]


def test_a_stopped_station_is_not_started_by_a_move(made) -> None:
    window, player, _ = made
    window.stop_station()
    window.choose_output(chose(FOCUSRITE))
    assert not window.radio_errands_in_flight, "nothing to move, nothing asked"
    settled(window)
    assert player.moved == []
    assert player.state is StreamState.STOPPED


def test_the_chosen_device_returning_takes_the_station(made) -> None:
    window, player, devices = made
    devices.listed = (SPEAKERS,)
    window.outputs_changed()
    window.choose_output(chose(FOCUSRITE))
    settled(window)
    assert player.moved == [], "the choice waits for its device"
    devices.listed = LISTED
    window.outputs_changed()
    settled(window)
    assert player.moved == [station(1)]


def test_a_new_default_takes_a_station_following_it(made) -> None:
    window, player, _ = made
    window.choose_output(OutputChoice())
    settled(window)
    window.output_moved(False)
    settled(window)
    assert player.moved == [station(1)]


def test_a_default_that_left_moves_nothing(made) -> None:
    window, player, _ = made
    window.output_moved(True)
    settled(window)
    assert player.moved == []


def test_a_stop_during_the_move_holds(made) -> None:
    window, player, _ = made
    player.connecting = threading.Event()
    window.choose_output(chose(FOCUSRITE))
    window.stop_playback()
    player.connecting.set()
    settled(window)
    assert player.state is StreamState.STOPPED
