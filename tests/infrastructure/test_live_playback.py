"""FR-R24: a station is fed through the chain every track is (RADIO.md 12).

The real engine (`WasapiPlayback`) feeds a `LiveReader` over a fake station
into `recording_device.RecordingStream`, so what reached the device is read
back exactly: the equalizer, the volume and the meter are the ones a track
meets, with nothing added for radio.
"""

from __future__ import annotations

import numpy as np
import pytest
from recording_device import PacedRecordingStream, RecordingStream, recording_opener
from station_fakes import (
    BLOCK,
    RATE,
    FakeStream,
    ScriptedConnect,
    settle,
    tone_blocks,
)

from stellody.domain.equalising import BAND_FREQUENCIES, MINIMUM_GAIN_DB, Equalisation
from stellody.domain.playback import OutputRequest
from stellody.domain.streaming import PREBUFFER_S, StreamState, frames_in
from stellody.infrastructure.audio import WasapiPlayback
from stellody.infrastructure.decode import DecodeError
from stellody.infrastructure.live_reader import LiveReader
from stellody.infrastructure.portaudio import MIXER_BIT_DEPTH

TONE_HZ = BAND_FREQUENCIES[BAND_FREQUENCIES.index(1000)]
READY = -(-frames_in(PREBUFFER_S, RATE) // BLOCK)
# Blocks enough to play well past the prebuffer and the filter's settling.
PLAYED = READY * 2
HALVED = 0.5
# Where the filter has settled, so a level read there is the steady one.
SETTLED = BLOCK
# A cut of the full range at the tone's own band takes most of it away.
CUT_AT_LEAST = 0.5


def _station() -> LiveReader:
    """A live reader over a station sending a steady 1 kHz tone, then holding."""
    live = LiveReader(
        "http://station.example/live",
        ScriptedConnect(FakeStream(tone_blocks(PLAYED, TONE_HZ), hold=True)),
    )
    live.start()
    assert live.wait_until_ready(1.0)
    return live


def _rms(samples: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(samples, dtype="float64"))))


def _played(player: WasapiPlayback, device: RecordingStream) -> np.ndarray:
    """Feed one station until the device holds its tone; what it was given."""
    live = _station()
    player.load_live(live, OutputRequest(sample_rate=RATE, bit_depth=0))
    player.play()
    wanted = PLAYED * BLOCK
    settle(lambda: device.written.shape[0] >= wanted)
    player.stop()
    return device.written[SETTLED:wanted]


@pytest.fixture
def device() -> RecordingStream:
    return RecordingStream()


def _player(device: RecordingStream, **opener) -> WasapiPlayback:
    return WasapiPlayback(
        opener=recording_opener(device, depth=MIXER_BIT_DEPTH, **opener)
    )


def test_the_station_reaches_the_device_untouched_when_nothing_shapes_it(
    device,
) -> None:
    written = _played(_player(device), device)
    expected = np.concatenate(tone_blocks(PLAYED, TONE_HZ))[SETTLED : PLAYED * BLOCK]
    np.testing.assert_array_equal(written, expected)


def test_the_volume_scales_it(device) -> None:
    player = _player(device)
    player.set_volume(HALVED)
    written = _played(player, device)
    expected = np.concatenate(tone_blocks(PLAYED, TONE_HZ))[SETTLED : PLAYED * BLOCK]
    np.testing.assert_allclose(written, expected * HALVED, rtol=1e-6)


def test_the_equalizer_shapes_it(device) -> None:
    player = _player(device)
    band = BAND_FREQUENCIES.index(TONE_HZ)
    player.set_equalisation(
        Equalisation().with_band(band, MINIMUM_GAIN_DB).switched(True)
    )
    written = _played(player, device)
    untouched = np.concatenate(tone_blocks(PLAYED, TONE_HZ))
    assert _rms(written) < _rms(untouched) * CUT_AT_LEAST


def test_the_meter_sees_it() -> None:
    """Paced like a device, so the tone is what is going out while it is read."""
    player = _player(PacedRecordingStream(RATE))
    live = _station()
    player.load_live(live, OutputRequest(sample_rate=RATE, bit_depth=0))
    player.set_visualising(True)
    player.play()
    settle(lambda: any(level > 0 for level in player.levels))
    player.stop()


def test_stopping_closes_the_station(device) -> None:
    player = _player(device)
    live = _station()
    player.load_live(live, OutputRequest(sample_rate=RATE, bit_depth=0))
    player.play()
    player.stop()
    assert live.state is StreamState.STOPPED
    assert device.closed


def test_a_stream_of_another_sample_type_is_refused(device) -> None:
    player = _player(device, dtype="int16")
    live = _station()
    try:
        with pytest.raises(DecodeError):
            player.load_live(live, OutputRequest(sample_rate=RATE, bit_depth=0))
        assert device.closed
    finally:
        live.close()
