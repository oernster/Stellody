"""PortAudio is never listed again while a stream is still being closed.

Reproduced by Oliver on 2026-12-08 with the installed build: a station
playing, the DAC unplugged and plugged back, then a station chosen. Stellody
died inside `Pa_CloseStream`, page heap catching a write to freed memory
(fault bucket 1988091441605667686, the same as 2026-12-03's crash).

Listing the devices again terminates PortAudio, which frees every stream it
holds. The engine let go of its session before closing that session's stream,
so the device question asked meanwhile from another thread read "nothing is
open", listed again and freed the stream the close was still working on.

Only the device is stood in for: the engine, its session and its feeder are
the real ones.
"""

from __future__ import annotations

import threading

import numpy as np
import pytest
import soundfile
from recording_device import RecordingStream, recording_opener

from stellody.domain.playback import OutputRequest
from stellody.domain.track import TrackSource
from stellody.infrastructure.audio import WasapiPlayback

RATE = 44100
DEPTH = 32
FRAMES = 4096
# Long enough for a thread to reach a gate on any machine; a test that times
# out here has found a deadlock rather than a slow runner.
REACH_SECONDS = 5.0


class StandInPortAudio:
    """Frees every open stream when listing again, as Pa_Terminate does."""

    def __init__(self) -> None:
        self.open: set[int] = set()
        self.freed: set[int] = set()
        self.closed_after_free = False
        self.relisted = 0

    def relist(self) -> None:
        self.relisted += 1
        self.freed |= self.open
        self.open.clear()

    def rates(self, _device, stream_open: bool) -> tuple[int, ...] | None:
        """What the output devices answer after a move: list again if free."""
        if stream_open:
            return None
        self.relist()
        return ()


class HeldStream(RecordingStream):
    """A stream whose close is held at a gate, as a gone device's close is."""

    def __init__(self, portaudio: StandInPortAudio) -> None:
        super().__init__()
        self._portaudio = portaudio
        portaudio.open.add(id(self))
        self.closing = threading.Event()
        self.let_go = threading.Event()

    def abort(self, ignore_errors: bool = True) -> None:
        self.closing.set()
        assert self.let_go.wait(REACH_SECONDS), "the close was never let go"

    def close(self, ignore_errors: bool = True) -> None:
        if id(self) in self._portaudio.freed:
            self._portaudio.closed_after_free = True
        self._portaudio.open.discard(id(self))
        super().close(ignore_errors)


@pytest.fixture
def tone(tmp_path) -> TrackSource:
    path = tmp_path / "tone.wav"
    soundfile.write(str(path), np.zeros((FRAMES, 1), dtype="float32"), RATE)
    return TrackSource(path=str(path))


def test_the_device_question_waits_out_a_close(tone) -> None:
    """Asked mid-close, the answer is unknown; nothing is listed again."""
    portaudio = StandInPortAudio()
    stream = HeldStream(portaudio)
    player = WasapiPlayback(opener=recording_opener(stream), rates=portaudio.rates)
    player.load(tone, OutputRequest(sample_rate=RATE, bit_depth=DEPTH))
    stopping = threading.Thread(target=player.stop)
    stopping.start()
    assert stream.closing.wait(REACH_SECONDS), "the stop never reached the close"

    answer = player.exclusive_rates

    stream.let_go.set()
    stopping.join(REACH_SECONDS)
    assert answer is None, "a close in progress is not a free device"
    assert portaudio.relisted == 0
    assert not portaudio.closed_after_free


def test_with_nothing_open_the_question_is_answered(tone) -> None:
    """The lock is only ever held for a change, never left behind."""
    portaudio = StandInPortAudio()
    stream = HeldStream(portaudio)
    stream.let_go.set()
    player = WasapiPlayback(opener=recording_opener(stream), rates=portaudio.rates)
    player.load(tone, OutputRequest(sample_rate=RATE, bit_depth=DEPTH))
    player.stop()

    assert player.exclusive_rates == ()
    assert portaudio.relisted == 1
    assert not portaudio.closed_after_free
