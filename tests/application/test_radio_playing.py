"""Playing a station: play and stop only (RADIO.md FR-R19, FR-R26, FR-R27).

The opened station, its opener and the engine are hand-written fakes.
"""

from __future__ import annotations

import pytest

from stellody.application.radio_playing import (
    ENDED,
    NO_REASON,
    RadioPlayer,
    RadioStatus,
)
from stellody.application.radio_ports import StationUnavailableError
from stellody.domain.playback import (
    OutputMode,
    OutputReport,
    OutputRequest,
    PlaybackError,
)
from stellody.domain.radio import Station
from stellody.domain.streaming import NowPlaying, StreamState

RATE = 48000
UUID = "96062a7b-0601-11e8-ae97-52543be04c81"
STATION = Station(uuid=UUID, name="Jazz", url="http://jazz.example/live")
MIXER_DEPTH = 32


class FakeLive:
    """An opened station that is ready or not, as told."""

    def __init__(self, ready=True, channels=2, failure="", state=StreamState.LIVE):
        self.ready = ready
        self.sample_rate = RATE
        self.channels = channels
        self.failure = failure
        self.state = state
        self.now_playing = NowPlaying(text="A - B", artist="A", title="B")
        self.closed = False
        self.waited: list[float] = []

    def wait_until_ready(self, timeout_s: float) -> bool:
        self.waited.append(timeout_s)
        return self.ready

    def close(self) -> None:
        self.closed = True


class FakeOpener:
    def __init__(self, live: FakeLive) -> None:
        self.live = live
        self.addresses: list[str] = []

    def open(self, address: str) -> FakeLive:
        self.addresses.append(address)
        return self.live


class FakePlayback:
    """The engine as radio uses it, recording what it was asked."""

    def __init__(self, refuses: bool = False) -> None:
        self.refuses = refuses
        self.requests: list[OutputRequest] = []
        self.loaded: list[FakeLive] = []
        self.plays = 0
        self.stops = 0
        self.pauses = 0
        self.failure = ""
        self.finished = False
        self.interrupted = False

    def load_live(self, station, request: OutputRequest) -> OutputReport:
        if self.refuses:
            raise PlaybackError("the device would not open")
        self.loaded.append(station)
        self.requests.append(request)
        return OutputReport(
            request=request,
            mode=OutputMode.SHARED,
            sample_rate=request.sample_rate,
            bit_depth=MIXER_DEPTH,
        )

    def play(self) -> None:
        self.plays += 1

    def pause(self) -> None:
        self.pauses += 1

    def stop(self) -> None:
        self.stops += 1


def player(live=None, playback=None, counted=None, timeout_s=3.0):
    live = live or FakeLive()
    playback = playback or FakePlayback()
    counts = counted if counted is not None else []
    made = RadioPlayer(
        playback,
        FakeOpener(live),
        count_play=counts.append,
        startup_timeout_s=timeout_s,
    )
    return made, live, playback


def test_a_station_is_played_live_through_a_shared_stream_at_its_rate() -> None:
    counted: list[str] = []
    radio, live, playback = player(counted=counted, timeout_s=7.0)
    report = radio.play(STATION)
    assert playback.requests == [
        OutputRequest(sample_rate=RATE, bit_depth=0, mode=OutputMode.SHARED)
    ]
    assert report.mode is OutputMode.SHARED
    assert playback.loaded == [live]
    assert playback.plays == 1
    assert live.waited == [7.0]
    assert counted == [UUID]


def test_a_player_built_without_the_directory_counts_nothing() -> None:
    playback = FakePlayback()
    radio = RadioPlayer(playback, FakeOpener(FakeLive()))
    radio.play(STATION)
    assert playback.plays == 1


def test_the_stream_address_is_the_station_s_own() -> None:
    opener = FakeOpener(FakeLive())
    radio = RadioPlayer(FakePlayback(), opener)
    radio.play(STATION)
    assert opener.addresses == [STATION.stream_url]


def test_a_station_of_the_listener_s_own_is_not_counted() -> None:
    counted: list[str] = []
    radio, _live, _playback = player(counted=counted)
    radio.play(Station(uuid="custom-1", name="Mine", url="http://mine.example/"))
    assert counted == []


@pytest.mark.parametrize(("failure", "said"), [("refused", "refused"), ("", NO_REASON)])
def test_a_station_not_ready_in_time_is_refused_with_its_reason(
    failure: str, said: str
) -> None:
    radio, live, playback = player(FakeLive(ready=False, failure=failure))
    with pytest.raises(StationUnavailableError, match=said):
        radio.play(STATION)
    assert live.closed
    assert playback.loaded == []


def test_more_than_two_channels_is_refused() -> None:
    radio, live, playback = player(FakeLive(channels=6))
    with pytest.raises(StationUnavailableError, match="6 channels"):
        radio.play(STATION)
    assert live.closed
    assert playback.loaded == []


def test_a_device_that_will_not_open_lets_the_station_go() -> None:
    radio, live, _playback = player(playback=FakePlayback(refuses=True))
    with pytest.raises(PlaybackError):
        radio.play(STATION)
    assert live.closed
    assert radio.status().state is StreamState.STOPPED


def test_there_is_no_pause() -> None:
    """FR-R26 (Oliver's ruling)."""
    assert not hasattr(RadioPlayer, "pause")


def test_stop_disconnects_and_keeps_the_station_selected() -> None:
    radio, _live, playback = player()
    radio.play(STATION)
    radio.stop()
    assert playback.stops == 1
    assert radio.station == STATION
    assert radio.status() == RadioStatus(station=STATION, state=StreamState.STOPPED)


def test_stop_with_nothing_playing_asks_nothing() -> None:
    radio, _live, playback = player()
    radio.stop()
    assert playback.stops == 0


def test_playing_another_station_stops_the_first() -> None:
    radio, _live, playback = player()
    radio.play(STATION)
    radio.play(STATION)
    assert playback.stops == 1
    assert playback.plays == 2


def test_the_status_carries_the_station_s_state_and_title() -> None:
    radio, live, _playback = player(FakeLive(state=StreamState.RECONNECTING))
    radio.play(STATION)
    status = radio.status()
    assert status.state is StreamState.RECONNECTING
    assert status.now_playing == live.now_playing


@pytest.mark.parametrize(("failure", "said"), [("gave up", "gave up"), ("", ENDED)])
def test_a_stream_that_has_ended_is_reported_failed(failure: str, said: str) -> None:
    radio, live, playback = player()
    radio.play(STATION)
    live.failure = failure
    playback.finished = True
    status = radio.status()
    assert status.state is StreamState.FAILED
    assert status.reason == said


def test_an_engine_that_failed_is_reported_with_its_reason() -> None:
    radio, _live, playback = player()
    radio.play(STATION)
    playback.failure = "the device refused"
    status = radio.status()
    assert status.state is StreamState.FAILED
    assert status.reason == "the device refused"


class TestReconnecting:
    """A station moved to another device is opened again there (FR-R73)."""

    def test_it_opens_the_station_again_without_counting_it(self) -> None:
        counted: list[str] = []
        opener = FakeOpener(FakeLive())
        playback = FakePlayback()
        radio = RadioPlayer(playback, opener, count_play=counted.append)
        radio.play(STATION)
        report = radio.reconnect()
        assert report is not None and report.mode is OutputMode.SHARED
        assert opener.addresses == [STATION.stream_url, STATION.stream_url]
        assert playback.plays == 2
        assert counted == [UUID], "one listen is one play"

    def test_with_nothing_connected_it_does_nothing(self) -> None:
        radio, _live, playback = player()
        assert radio.reconnect() is None
        radio.play(STATION)
        radio.stop()
        assert radio.reconnect() is None
        assert playback.plays == 1


class TestHolding:
    """FR-R84: silent while the output settles, then let go or moved."""

    def test_a_station_connected_falls_silent(self) -> None:
        radio, _live, playback = player()
        radio.play(STATION)
        radio.hold()
        assert playback.pauses == 1

    def test_with_nothing_connected_the_engine_is_left_alone(self) -> None:
        radio, _live, playback = player()
        radio.hold()
        assert playback.pauses == 0
        assert radio.let_go() is False

    def test_a_stream_already_lost_is_left_as_it_is(self) -> None:
        radio, _live, playback = player()
        radio.play(STATION)
        playback.interrupted = True
        radio.hold()
        assert playback.pauses == 0


class TestALostDevice:
    """FR-R83: a station whose device went away is let go of, kept in hand.

    Reported by Oliver on 2026-12-08: with the device unplugged the station
    still read as playing, so Play was locked out and only Stop was offered,
    for a feed that was feeding nothing.
    """

    def test_it_is_stopped_and_kept_selected(self) -> None:
        radio, _live, playback = player()
        radio.play(STATION)
        playback.interrupted = True
        assert radio.let_go_of_a_lost_device() is True
        assert playback.stops == 1
        assert radio.status() == RadioStatus(station=STATION, state=StreamState.STOPPED)

    def test_a_station_still_heard_is_left_alone(self) -> None:
        radio, _live, playback = player()
        radio.play(STATION)
        assert radio.let_go_of_a_lost_device() is False
        assert playback.stops == 0

    def test_with_nothing_connected_there_is_nothing_to_let_go(self) -> None:
        radio, _live, playback = player()
        playback.interrupted = True
        assert radio.let_go_of_a_lost_device() is False
        assert playback.stops == 0
