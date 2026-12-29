"""Letting go of a stream whose device has gone takes no waiting.

In Oliver's diary of 2026-12-28 following a move of the output took 2.2
seconds: the feeder was inside a write to headphones that had gone, so ending
the session waited its whole two seconds for a thread that was not coming back,
with the window's thread held meanwhile. Cutting the stream off is what frees
the write, so it has to come first.
"""

from __future__ import annotations

import threading
import time

import numpy as np
import pytest
import sounddevice
import soundfile
from recording_device import RecordingStream, recording_opener

from stellody.domain.playback import OutputRequest
from stellody.domain.track import TrackSource
from stellody.infrastructure.audio import WasapiPlayback
from stellody.infrastructure.session import JOIN_TIMEOUT_SECONDS

RATE = 44100
DEPTH = 32
FRAMES = 20000
REACH_SECONDS = 5.0


class StuckStream(RecordingStream):
    """A stream whose write comes back only once the stream is cut off."""

    def __init__(self) -> None:
        super().__init__()
        self.writing = threading.Event()
        self.cut = threading.Event()

    def write(self, block: np.ndarray) -> None:
        self.writing.set()
        self.cut.wait(REACH_SECONDS)
        raise sounddevice.PortAudioError("Stream is stopped")

    def abort(self, ignore_errors: bool = True) -> None:
        self.cut.set()


@pytest.fixture
def stuck(tmp_path):
    """An engine held inside a write, its stream and the interruptions told."""
    path = tmp_path / "tone.wav"
    soundfile.write(str(path), np.zeros((FRAMES, 2), dtype="float32"), RATE)
    stream = StuckStream()
    player = WasapiPlayback(opener=recording_opener(stream))
    told: list[str] = []
    player.when_interrupted(lambda: told.append("lost"))
    player.load(
        TrackSource(path=str(path)), OutputRequest(sample_rate=RATE, bit_depth=DEPTH)
    )
    player.play()
    assert stream.writing.wait(REACH_SECONDS), "the feeder never reached a write"
    return player, stream, told


def test_the_stream_is_let_go_of_at_once(stuck) -> None:
    player, stream, _told = stuck
    began = time.monotonic()
    player.stop()
    assert time.monotonic() - began < JOIN_TIMEOUT_SECONDS / 2
    assert stream.closed


def test_a_stream_being_ended_is_not_a_device_going(stuck) -> None:
    """Else every switch would say the device was lost, as the diary did."""
    player, _stream, told = stuck
    player.stop()
    assert told == []
