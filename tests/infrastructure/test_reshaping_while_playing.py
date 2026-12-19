"""A curve changed while a stream is open carries on from the running filter.

Reported 2026-12-19 as slight clipping heard while a slider moved: every step
of a dragged slider built the filter afresh, starting each band from silence
and the limiter from no reduction. `test_filtering.py` measures that carrying
on removes the click; this pins that the real engine does carry on, read
through a stream that is loaded but not playing, so nothing races the check.
"""

from __future__ import annotations

import copy

import numpy as np
from recording_device import RecordingStream, recording_opener
from station_fakes import BLOCK, RATE, FakeStream, ScriptedConnect, tone_blocks

from stellody.domain.equalising import (
    BAND_FREQUENCIES,
    Equalisation,
    cascade,
    limiting,
)
from stellody.domain.playback import OutputRequest
from stellody.domain.streaming import PREBUFFER_S, frames_in
from stellody.infrastructure.audio import WasapiPlayback
from stellody.infrastructure.live_reader import LiveReader
from stellody.infrastructure.portaudio import MIXER_BIT_DEPTH

TONE_HZ = BAND_FREQUENCIES[1]
# Enough for the station to pass its prebuffer, as test_live_playback feeds it.
BLOCKS = -(-frames_in(PREBUFFER_S, RATE) // BLOCK) * 2
BEFORE_DB = 6.0
AFTER_DB = 7.0


def curve(gain_db: float) -> Equalisation:
    """The lowest-but-one band at `gain_db`, switched on."""
    return Equalisation(enabled=True).with_band(1, gain_db)


def test_a_curve_changed_while_open_carries_on_from_the_running_filter() -> None:
    player = WasapiPlayback(
        opener=recording_opener(RecordingStream(), depth=MIXER_BIT_DEPTH)
    )
    player.set_equalisation(curve(BEFORE_DB))
    live = LiveReader(
        "http://station.example/live",
        ScriptedConnect(FakeStream(tone_blocks(BLOCKS, TONE_HZ), hold=True)),
    )
    live.start()
    assert live.wait_until_ready(1.0)
    player.load_live(live, OutputRequest(sample_rate=RATE, bit_depth=0))
    try:
        first, second, *_ = tone_blocks(BLOCKS, TONE_HZ)
        player._session.filtering.process(first.copy())
        expected = (
            copy.deepcopy(player._session.filtering)
            .redesigned(cascade(curve(AFTER_DB), RATE), limiting(RATE))
            .process(second.copy())
        )
        player.set_equalisation(curve(AFTER_DB))
        carried = player._session.filtering.process(second.copy())
        assert np.array_equal(carried, expected), "the filter started over"
    finally:
        player.stop()
