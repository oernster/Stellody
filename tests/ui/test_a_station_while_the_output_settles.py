"""A station is held while the output settles, then let go or moved.

The library and the radio play through one engine, so the hold of `OUTPUTS.md`
FR-O24 falls on a station too. These join the real transport and the real
radio player over one stand-in engine, as the application does: with an engine
each, a station left silent and still reading as playing goes unseen.
"""

from __future__ import annotations

import pytest
from output_support import FOCUSRITE, Devices, chose
from radio_support import StandInRadio, settled, station
from recording_player import RecordingPlayer
from tray_support import RememberingStore, album, build

from stellody.application.radio_playing import ENDED, RadioPlayer
from stellody.domain.playback import OutputReport, OutputRequest, PlaybackState
from stellody.domain.streaming import StreamState
from stellody.ui.radio_output import DEVICE_WENT_MESSAGE

RATE = 48000
STATION = station(1)


class Live:
    """A station connected and ready at once."""

    sample_rate = RATE
    channels = 2
    failure = ""
    state = StreamState.LIVE
    now_playing = None

    def wait_until_ready(self, _timeout_s: float) -> bool:
        return True


class Opener:
    """Answers a ready station, recording each address asked for."""

    def __init__(self) -> None:
        self.addresses: list[str] = []

    def open(self, address: str) -> Live:
        self.addresses.append(address)
        return Live()


class SharedEngine(RecordingPlayer):
    """The one engine, taking tracks and stations alike."""

    def load_live(self, _reader: Live, request: OutputRequest) -> OutputReport:
        self.calls.append("load live")
        self.state = PlaybackState.PAUSED
        return OutputReport(
            request=request,
            mode=request.mode,
            sample_rate=request.sample_rate,
            bit_depth=32,
        )


@pytest.fixture(params=[False, True], ids=["nothing queued", "a track queued"])
def made(application, request):
    """A window with a station playing, over an engine it shares."""
    engine, opener, radio = SharedEngine(), Opener(), StandInRadio()
    radio.player = RadioPlayer(engine, opener)
    window = build(RememberingStore(), engine, radio=radio)
    window.start_choosing_outputs(Devices())
    if request.param:
        held = album()
        window._transport.play_album(held, held.tracks[0])
    window.enter_radio()
    window.play_station(STATION)
    settled(window)
    assert engine.state is PlaybackState.PLAYING
    engine.calls.clear()
    opener.addresses.clear()
    yield window, engine, opener
    window.close()


def test_the_station_stops_sounding_at_once(made) -> None:
    window, engine, _ = made
    window.output_settling()
    assert engine.state is not PlaybackState.PLAYING


def test_its_device_going_leaves_it_ready_to_play_again(made) -> None:
    """Held by the pause, no write fails, so nothing else says it stopped."""
    window, engine, opener = made
    window.output_settling()
    window.output_moved(left=True)
    settled(window)
    assert not window.radio_live()
    assert window._tray.play_button.isEnabled()
    assert window.statusBar().currentMessage() == DEVICE_WENT_MESSAGE
    assert opener.addresses == [], "nothing starts by itself"
    window.press_radio_play()
    settled(window)
    assert engine.state is PlaybackState.PLAYING


def test_a_default_chosen_by_the_listener_takes_it(made) -> None:
    window, engine, opener = made
    window.output_settling()
    window.output_moved(left=False)
    settled(window)
    assert opener.addresses == [STATION.stream_url]
    assert "load" not in engine.calls, "a library track was opened over it"
    assert window.radio_live()
    assert engine.state is PlaybackState.PLAYING


def test_a_station_on_a_named_device_is_left_alone(made) -> None:
    window, engine, opener = made
    window.choose_output(chose(FOCUSRITE))
    settled(window)
    opener.addresses.clear()
    window.output_settling()
    window.output_moved(left=True)
    settled(window)
    assert "load" not in engine.calls, "a library track was opened over it"
    assert opener.addresses == []
    assert engine.state is PlaybackState.PLAYING


def test_a_station_that_ends_starts_no_song(made) -> None:
    """The transport polls the engine both share, whatever is on it."""
    window, engine, _ = made
    engine.finished = True
    window._poll_transport()
    assert engine.calls == []
    assert ENDED in window.station_words()


def test_a_default_that_just_arrived_takes_it_with_no_hold(made) -> None:
    window, engine, opener = made
    window.output_moved(left=False)
    settled(window)
    assert opener.addresses == [STATION.stream_url]
    assert "load" not in engine.calls, "a library track was opened over it"
    assert engine.state is PlaybackState.PLAYING
