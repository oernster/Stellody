"""A station's buffered reader against fake connections (RADIO.md section 12).

No network and no device: connections are `station_fakes` streams, the clock
and the wait between attempts are fakes, so the reconnect schedule is read
exactly rather than waited out.
"""

from __future__ import annotations

import time

import numpy as np
from station_fakes import (
    BLOCK,
    RATE,
    STEREO,
    FakeClock,
    FakePause,
    FakeStream,
    ScriptedConnect,
    blocks,
    settle,
)

from stellody.domain.streaming import (
    PREBUFFER_S,
    NowPlaying,
    StreamState,
    frames_in,
    reconnect_delay,
)
from stellody.infrastructure.live_reader import (
    CHANGED_FORMAT,
    LiveReader,
    LiveStations,
)

ADDRESS = "http://station.example/live"
# Enough blocks to pass the prebuffer, worked out rather than counted.
READY = -(-frames_in(PREBUFFER_S, RATE) // BLOCK)
# Long enough to be sure a read did not wait on anything.
INSTANT_S = 0.05


def reader(connect, clock=None) -> LiveReader:
    """A started reader over `connect`, waiting on a fake clock."""
    clock = clock or FakeClock()
    made = LiveReader(ADDRESS, connect, clock=clock, pause=FakePause(clock))
    made.start()
    return made


def expected_delays() -> list[float]:
    """The whole schedule after one drop, worked out from the domain's rule."""
    taken, since = [], 0.0
    while (delay := reconnect_delay(len(taken), since)) is not None:
        taken.append(delay)
        since += delay
    return taken


class TestStarting:
    """FR-R19."""

    def test_it_goes_live_once_the_prebuffer_is_held(self) -> None:
        live = reader(ScriptedConnect(FakeStream(blocks(READY), hold=True)))
        try:
            assert live.wait_until_ready(1.0)
            assert (live.sample_rate, live.channels) == (RATE, STEREO)
            assert live.state is StreamState.LIVE
        finally:
            live.close()

    def test_it_is_not_live_on_less_than_the_prebuffer(self) -> None:
        live = reader(ScriptedConnect(FakeStream(blocks(READY - 1), hold=True)))
        try:
            assert not live.wait_until_ready(INSTANT_S)
            assert live.state is StreamState.CONNECTING
        finally:
            live.close()

    def test_a_station_that_never_answers_keeps_its_reason(self) -> None:
        live = reader(ScriptedConnect(OSError("refused")))
        try:
            assert not live.wait_until_ready(1.0)
            assert live.failure == "refused"
        finally:
            live.close()

    def test_the_stations_opener_starts_each_one(self) -> None:
        stations = LiveStations(ScriptedConnect(FakeStream(blocks(READY), hold=True)))
        live = stations.open(ADDRESS)
        try:
            assert live.wait_until_ready(1.0)
        finally:
            live.close()


class TestReading:
    """FR-R25: what is held, padded with silence, never a wait."""

    def test_a_read_hands_back_what_was_decoded(self) -> None:
        live = reader(ScriptedConnect(FakeStream(blocks(READY), hold=True)))
        try:
            live.wait_until_ready(1.0)
            taken = live.read(BLOCK)
            assert taken.shape == (BLOCK, STEREO)
            assert np.all(taken == np.float32(0.25))
            assert live.frame == live.frame_count == BLOCK
        finally:
            live.close()

    def test_a_starved_read_is_padded_with_silence_at_once(self) -> None:
        live = reader(ScriptedConnect(FakeStream(blocks(READY), hold=True)))
        try:
            live.wait_until_ready(1.0)
            live.read(READY * BLOCK - BLOCK // 2)
            started = time.monotonic()
            taken = live.read(BLOCK)
            assert time.monotonic() - started < INSTANT_S
            assert np.all(taken[: BLOCK // 2] == np.float32(0.25))
            assert np.all(taken[BLOCK // 2 :] == 0)
        finally:
            live.close()

    def test_a_seek_changes_nothing(self) -> None:
        live = reader(ScriptedConnect(FakeStream(blocks(READY), hold=True)))
        try:
            live.wait_until_ready(1.0)
            live.seek(12345)
            assert live.frame == 0
            assert (live.bit_depth, live.floating, live.dtype) == (0, True, "float32")
        finally:
            live.close()

    def test_titles_are_kept_as_the_stream_says_them(self) -> None:
        stream = FakeStream(blocks(READY), hold=True, titles=("A  - B",))
        live = reader(ScriptedConnect(stream))
        try:
            live.wait_until_ready(1.0)
            assert live.now_playing == NowPlaying(text="A - B", artist="A", title="B")
        finally:
            live.close()


class TestReconnecting:
    """FR-R20 and FR-R21, on a fake clock."""

    def test_a_drop_is_answered_on_the_schedule_until_the_limit(self) -> None:
        clock = FakeClock()
        pause = FakePause(clock)
        connect = ScriptedConnect(
            FakeStream(blocks(READY), then=OSError("dropped")), OSError("down")
        )
        live = LiveReader(ADDRESS, connect, clock=clock, pause=pause)
        live.start()
        try:
            settle(lambda: live.state is StreamState.FAILED)
            assert pause.delays == expected_delays()
            assert len(connect.addresses) == len(expected_delays()) + 1
        finally:
            live.close()

    def test_it_gives_up_after_the_limit(self) -> None:
        live = reader(ScriptedConnect(FakeStream(blocks(READY)), OSError("down")))
        try:
            settle(lambda: live.state is StreamState.FAILED)
            assert live.failure == "down"
            remaining = live.read(READY * BLOCK)
            assert remaining.shape[0] == READY * BLOCK
            assert live.read(BLOCK).shape[0] == 0
        finally:
            live.close()

    def test_it_reports_reconnecting_then_live_again(self) -> None:
        clock = FakeClock()
        waiting: list[StreamState] = []
        live = LiveReader(
            ADDRESS,
            ScriptedConnect(
                FakeStream(blocks(READY), then=OSError("dropped")),
                FakeStream(blocks(1), hold=True),
            ),
            clock=clock,
            pause=lambda s: waiting.append(live.state) or True,
        )
        live.start()
        try:
            settle(lambda: len(waiting) == 1 and live.state is StreamState.LIVE)
            assert waiting == [StreamState.RECONNECTING]
        finally:
            live.close()

    def test_a_new_rate_mid_stream_fails_the_station(self) -> None:
        live = reader(
            ScriptedConnect(
                FakeStream(blocks(READY)),
                FakeStream(blocks(1), rate=RATE // 2, hold=True),
            )
        )
        try:
            settle(lambda: live.state is StreamState.FAILED)
            assert live.failure == CHANGED_FORMAT
        finally:
            live.close()


class TestStopping:
    """FR-R22."""

    def test_closing_ends_the_connection_and_the_thread(self) -> None:
        stream = FakeStream(blocks(READY), hold=True)
        live = reader(ScriptedConnect(stream))
        live.wait_until_ready(1.0)
        live.close()
        assert stream.closed.is_set()
        # Closed by the station's own thread, never by the one closing the
        # reader: freeing a decoder mid decode ended the process (exit 3).
        assert stream.closed_on is not None
        assert stream.closed_on.name == "stellody-station"
        assert live.state is StreamState.STOPPED
        assert live.read(BLOCK).shape[0] == 0

    def test_closing_during_a_wait_ends_it_at_once(self) -> None:
        live = LiveReader(ADDRESS, ScriptedConnect(OSError("down")))
        live.start()
        settle(lambda: live.failure == "down")
        started = time.monotonic()
        live.close()
        assert time.monotonic() - started < 1.0
        assert live.state is StreamState.STOPPED

    def test_closing_twice_is_harmless(self) -> None:
        with reader(ScriptedConnect(FakeStream(blocks(READY), hold=True))) as live:
            live.close()
        assert live.state is StreamState.STOPPED
