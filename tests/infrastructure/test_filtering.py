"""Running the cascade over blocks, measured rather than listened to.

A tone is put through at a band's own frequency and what comes out is measured
against what went in, which is the only way to say that the equalizer does what
it says. The same tone is then put through in one piece and in blocks; the
two must agree: a filter whose memory does not survive a block boundary sounds
like a tick at every boundary and looks perfectly correct in a single-block
test.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from stellody.domain.equalising import (
    BAND_FREQUENCIES,
    MAXIMUM_GAIN_DB,
    Equalisation,
    cascade,
    limiting,
)
from stellody.infrastructure import diary
from stellody.infrastructure.filtering import (
    FLOAT_LIMIT,
    BiquadCascade,
    note_curve_change,
)

RATE = 44100
SECONDS = 1
BLOCK = 4096
LIFT_DB = 6.0
CENTRE = BAND_FREQUENCIES[5]
TONE_LEVEL = 0.25
# The sample peak of the record the clipping was reported on, as decoded.
MASTERED_PEAK = 0.966
# The largest sample an AAC decode of a loud master was measured handing back.
DECODER_OVER = 1.24
# The filter has to settle before its output means anything, so the first
# tenth of a second is measured over rather than against.
SETTLED = RATE // 10
# What a caught peak may leave behind on a steady tone, as a share of the tone.
# Measured 2026-12-19 at +12 dB on a tone at MASTERED_PEAK: 0.00% at 31 Hz and
# 0.02% at 1 kHz, against 34.93% for the hard clip this replaced and 4.95% at
# 31 Hz for a limiter that let go between crests.
DISTORTION_PERCENT = 0.5
# A quiet passage after a loud one must be back at its lifted level within
# this long. Measured at -0.09 dB eight tenths of a second after.
RECOVERED_SECONDS = 1
RECOVERED_DB = 0.25
QUIET_LEVEL = 0.1
# How much sharper the sharpest change may be while a slider is dragged than
# with the curve standing still. Measured 2026-12-19: at most 1.02 times with
# the running state carried, against 8.3 to 150 times rebuilt at every step.
DRAG_SHARPNESS = 1.25
# A slider dragged a step a block, within one side of nought and across it.
DRAGS = (tuple(range(6, 13)), tuple(range(3, -4, -1)))
DRAGGED_BAND = 1
HELD_BAND = 7


def tone(frequency: int, frames: int, channels: int = 2) -> np.ndarray:
    """A steady sine, which is what a frequency response is measured with."""
    time = np.arange(frames, dtype="float64") / RATE
    wave = (TONE_LEVEL * np.sin(2 * math.pi * frequency * time)).astype("float32")
    return np.repeat(wave.reshape(-1, 1), channels, axis=1)


def in_blocks(filtering: BiquadCascade, samples: np.ndarray) -> np.ndarray:
    """The same samples through the cascade a block at a time."""
    pieces = [
        filtering.process(samples[start : start + BLOCK].copy())
        for start in range(0, len(samples), BLOCK)
    ]
    return np.concatenate(pieces, axis=0)


def gain_db(before: np.ndarray, after: np.ndarray) -> float:
    """How much louder the tone came out, over the settled part of it."""
    was = np.sqrt(np.mean(before[SETTLED:, 0].astype("float64") ** 2))
    now = np.sqrt(np.mean(after[SETTLED:, 0].astype("float64") ** 2))
    return 20.0 * math.log10(now / was)


def lifted(band_frequency: int, gain: float = LIFT_DB) -> BiquadCascade:
    """A cascade holding one band, lifted, with the limiter the engine uses."""
    band = BAND_FREQUENCIES.index(band_frequency)
    setting = Equalisation(enabled=True).with_band(band, gain)
    return BiquadCascade(cascade(setting, RATE), limiting(RATE))


def mixed(level: float, frames: int) -> np.ndarray:
    """Bass under a middle tone, the bass at the slider being dragged."""
    bass = tone(BAND_FREQUENCIES[DRAGGED_BAND], frames) * 0.6
    middle = tone(CENTRE, frames) * 0.4
    return (bass + middle) * (level / TONE_LEVEL)


def designed(gain: int) -> tuple:
    """The sections and limiter for the dragged band at `gain`, one band held."""
    setting = (
        Equalisation(enabled=True)
        .with_band(DRAGGED_BAND, float(gain))
        .with_band(HELD_BAND, LIFT_DB)
    )
    return cascade(setting, RATE), limiting(RATE)


def dragged(samples: np.ndarray, steps: tuple[int, ...]) -> np.ndarray:
    """The samples with the slider moved one step at each block, as it plays."""
    filtering = BiquadCascade(*designed(steps[0]))
    pieces = []
    for index, start in enumerate(range(0, len(samples), BLOCK)):
        if 0 < index < len(steps):
            filtering = filtering.redesigned(*designed(steps[index]))
        pieces.append(filtering.process(samples[start : start + BLOCK].copy()))
    return np.concatenate(pieces, axis=0)


def sharpest(samples: np.ndarray) -> float:
    """The sharpest change from one sample to the next: where a click shows.

    Past the first block, where the filter is still starting from silence.
    """
    return float(np.abs(np.diff(samples[BLOCK:, 0].astype("float64"), n=2)).max())


def distortion_percent(samples: np.ndarray, frequency: int) -> float:
    """What is left once the best-fitting sine at `frequency` is taken away.

    Said as a share of that sine, over the settled part: a tone turned down
    whole leaves nothing, while a tone with its tops squared off leaves the
    harmonics the squaring made.
    """
    settled = samples[SETTLED:, 0].astype("float64")
    time = (np.arange(len(settled)) + SETTLED) / RATE
    angle = 2 * math.pi * frequency * time
    basis = np.column_stack([np.sin(angle), np.cos(angle)])
    fit = basis @ np.linalg.lstsq(basis, settled, rcond=None)[0]
    left = np.sqrt(np.mean((settled - fit) ** 2))
    return 100 * left / np.sqrt(np.mean(fit**2))


def test_a_flat_cascade_hands_the_block_straight_back() -> None:
    """Not a copy and not a rounding: the very same object, untouched.

    This is what keeps an exclusive stream bit perfect while the equalizer is
    off; it also makes a flat equalizer cost nothing rather than little.
    """
    block = tone(CENTRE, BLOCK)
    filtering = BiquadCascade(cascade(Equalisation(), RATE))
    assert filtering.process(block) is block


def test_a_lifted_band_stands_above_the_rest_by_what_was_asked() -> None:
    """The measurement the milestone asks for: the bands change what is heard.

    Said against a frequency three octaves away.
    """
    distant = BAND_FREQUENCIES[2]
    near = tone(CENTRE, RATE * SECONDS)
    far = tone(distant, RATE * SECONDS)
    lifted_by = gain_db(near, in_blocks(lifted(CENTRE), near))
    far_moved = gain_db(far, in_blocks(lifted(CENTRE), far))
    assert lifted_by - far_moved == pytest.approx(LIFT_DB, abs=1.0)


def test_a_lifted_band_comes_out_louder_by_what_was_asked() -> None:
    """A lift is heard as a lift, against the input itself."""
    samples = tone(CENTRE, RATE * SECONDS)
    out = in_blocks(lifted(CENTRE), samples)
    assert gain_db(samples, out) == pytest.approx(LIFT_DB, abs=0.2)


@pytest.mark.parametrize("band", (BAND_FREQUENCIES[0], CENTRE))
def test_a_distant_band_is_not_turned_down_by_a_lift(band: int) -> None:
    """The defect reported on 2026-12-19: raising a slider quietened the rest.

    The whole curve was brought down by its lift, so a band three octaves or
    more away came out quieter by the full amount.
    """
    distant = BAND_FREQUENCIES[BAND_FREQUENCIES.index(band) + 4]
    samples = tone(distant, RATE * SECONDS)
    out = in_blocks(lifted(band, MAXIMUM_GAIN_DB), samples)
    assert gain_db(samples, out) == pytest.approx(0.0, abs=0.2)


def test_a_cut_band_makes_its_own_frequency_quieter() -> None:
    """A cut is not merely a lift with the sign of the label changed."""
    samples = tone(CENTRE, RATE * SECONDS)
    out = in_blocks(lifted(CENTRE, -LIFT_DB), samples)
    assert gain_db(samples, out) == pytest.approx(-LIFT_DB, abs=0.2)


@pytest.mark.parametrize("band", (BAND_FREQUENCIES[0], CENTRE))
def test_a_record_mastered_to_the_ceiling_is_caught_not_clipped(band: int) -> None:
    """The defect reported on 2026-09-15, as the engine meets it.

    A record limited to just under full scale had nowhere to go when a band
    raised it: every lifted peak was cut off at the ceiling, heard as static at
    the same moments on every play. Through the largest lift the sliders
    offer, the tone must stay under the ceiling with its shape intact. 31 Hz is
    the band that was reported; it is also the one a limiter letting go
    between crests got wrong.
    """
    samples = tone(band, RATE * SECONDS) * (MASTERED_PEAK / TONE_LEVEL)
    out = in_blocks(lifted(band, MAXIMUM_GAIN_DB), samples)
    assert np.abs(out).max() <= FLOAT_LIMIT
    assert distortion_percent(out, band) < DISTORTION_PERCENT, "the tops squared"


def test_a_quiet_passage_after_a_loud_one_gets_its_lift_back() -> None:
    """The limiter lets go, so one loud moment does not hold the track down."""
    loud = tone(CENTRE, RATE) * (MASTERED_PEAK / TONE_LEVEL)
    quiet = tone(CENTRE, RATE * (RECOVERED_SECONDS + 1)) * (QUIET_LEVEL / TONE_LEVEL)
    out = in_blocks(lifted(CENTRE), np.concatenate([loud, quiet]))
    after = np.abs(out[RATE * (RECOVERED_SECONDS + 1) :, 0]).max()
    expected = QUIET_LEVEL * 10 ** (LIFT_DB / 20)
    assert 20 * math.log10(after / expected) == pytest.approx(0.0, abs=RECOVERED_DB)


@pytest.mark.parametrize("level", (TONE_LEVEL, MASTERED_PEAK))
def test_the_memory_survives_a_block_boundary(level: float) -> None:
    """A filter restarted at every block ticks at every block.

    At the mastered level the limiter is working too, so its gain and its
    hold are what must carry across the seam as well as the filter's memory.
    """
    samples = tone(CENTRE, RATE // 2) * (level / TONE_LEVEL)
    whole = lifted(CENTRE, MAXIMUM_GAIN_DB).process(samples.copy())
    blocked = in_blocks(lifted(CENTRE, MAXIMUM_GAIN_DB), samples)
    assert np.allclose(whole, blocked, atol=1e-6), "the seams show"


def test_resetting_forgets_what_has_been_through() -> None:
    """A seek lands somewhere else entirely, so the old tail is not wanted.

    That includes a reduction the limiter was still holding from before.
    """
    loud = tone(CENTRE, BLOCK) * (MASTERED_PEAK / TONE_LEVEL)
    samples = tone(CENTRE, BLOCK)
    fresh = lifted(CENTRE).process(samples.copy())
    filtering = lifted(CENTRE)
    filtering.process(loud)
    filtering.reset()
    again = filtering.process(samples.copy())
    assert np.array_equal(fresh, again), "a reset cascade starts over exactly"


def test_a_boost_is_held_at_the_ceiling_rather_than_wrapping_round() -> None:
    """An integer that overflows turns a loud passage into noise.

    A full-scale tone at the lifted frequency goes well past full scale in
    floating point; it must come out held at the integer's own ceiling.
    """
    ceiling = np.iinfo("int16").max
    loud = (tone(CENTRE, BLOCK) * (ceiling / TONE_LEVEL)).astype("int16")
    out = lifted(CENTRE, MAXIMUM_GAIN_DB).process(loud)
    assert out.max() <= ceiling
    assert out.min() >= -ceiling


def test_a_decoder_over_is_held_at_unity() -> None:
    """The same ceiling, said in the units a float stream uses.

    A lossy decoder hands back samples past full scale on a loud master,
    measured at up to 1.24 on an AAC file; the limiter catches it like any
    other peak.
    """
    over = tone(CENTRE, BLOCK) * (DECODER_OVER / TONE_LEVEL)
    out = lifted(CENTRE, LIFT_DB).process(over)
    assert out.max() == pytest.approx(FLOAT_LIMIT)
    assert out.min() >= -FLOAT_LIMIT


@pytest.mark.parametrize("steps", DRAGS)
@pytest.mark.parametrize("level", (TONE_LEVEL, MASTERED_PEAK))
def test_dragging_a_slider_does_not_click(steps, level: float) -> None:
    """Reported 2026-12-19: slight clipping heard while a slider moved.

    Every step built the filter afresh, starting each band from silence and
    the limiter from no reduction. Dragged through nought, the band's section
    was also dropped and added back. At the mastered level the limiter is
    working, so its state must carry too.
    """
    samples = mixed(level, BLOCK * (len(steps) + 2))
    still = in_blocks(BiquadCascade(*designed(steps[-1])), samples)
    assert sharpest(dragged(samples, steps)) < sharpest(still) * DRAG_SHARPNESS


def test_the_first_move_off_a_flat_curve_starts_from_silence() -> None:
    """A flat curve ran no filter, so there is nothing to carry from it."""
    samples = tone(CENTRE, BLOCK)
    sections, limits = designed(LIFT_DB)
    fresh = BiquadCascade(sections, limits).process(samples.copy())
    flat = BiquadCascade(cascade(Equalisation(), RATE), limits)
    flat.process(samples.copy())
    moved = flat.redesigned(sections, limits).process(samples.copy())
    assert np.array_equal(fresh, moved)


def test_a_curve_change_writes_what_the_limiter_did_before_it() -> None:
    """TEMPORARY instrument: one diary line per change, read after a run."""
    filtering = lifted(CENTRE, MAXIMUM_GAIN_DB)
    filtering.process(tone(CENTRE, BLOCK) * (MASTERED_PEAK / TONE_LEVEL))
    assert filtering.tally.frames == BLOCK
    assert 0 < filtering.tally.caught < BLOCK
    assert filtering.tally.loudest > FLOAT_LIMIT
    note_curve_change(filtering.tally, Equalisation(enabled=True), RATE)
    note_curve_change(BiquadCascade().tally, Equalisation(enabled=True), RATE)
    caught, idle = diary.location().read_text(encoding="utf-8").splitlines()
    assert f"caught {filtering.tally.caught} frames" in caught
    assert "0.09 s played" in caught
    assert "caught 0 frames (0.00%), deepest 0.0 dB" in idle


def test_a_block_that_changes_its_channel_count_is_given_new_memory() -> None:
    """One channel's memory carried into two would leak between them."""
    filtering = lifted(CENTRE)
    filtering.process(tone(CENTRE, BLOCK, channels=2))
    mono = filtering.process(tone(CENTRE, BLOCK, channels=1))
    assert mono.shape[1] == 1
