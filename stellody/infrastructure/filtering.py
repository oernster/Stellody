"""Running a cascade of biquads over successive blocks of samples.

The domain designs the sections; this applies them and holds their memory,
which is the one thing that has to survive from one block to the next. A filter
restarted at every boundary would tick at every boundary.

**One pass over the samples, every section applied to each in turn.** Walking
the array once per section was measured at 25.4 milliseconds for ten bands
against 6.9 for this, where a block is 92.9 milliseconds of audio: the cost is
the indexing rather than the arithmetic, so the fewer passes over the array the
better. The samples are taken out to a Python list for the same reason, since
reading one element of a numpy array costs several times what reading one
element of a list does.

**A lift past the ceiling is caught, not clipped.** After the sections, a peak
limiter turns the level down at the very sample that would go over full scale,
by exactly enough, holds that for as long as it was told to, then eases back
towards unity at the rate it was given.
Clipping squares off the top of every loud wave, heard as static; the limiter
turns the loud moment down as a whole and leaves its shape alone. It reads the
loudest channel and turns them all down together, so a loud left does not
shift the stereo image. It looks at no samples ahead, so nothing is delayed.

Nothing here knows what a frequency is. It is handed coefficients and a release
rate and it multiplies.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from stellody.domain.equalising import UNITY_GAIN, Biquad, Equalisation, Limiting
from stellody.infrastructure import diary

FLOAT_LIMIT = 1.0
# TEMPORARY instrument figures, for `note_curve_change` alone.
PERCENT = 100
DECIBELS_PER_DECADE = 20.0
SILENCE_FLOOR = 1e-9
# A limiter that lets go at once: a plain ceiling, for a cascade built with no
# sample rate to design a release for.
PLAIN_CEILING = Limiting()


@dataclass(slots=True)
class LimiterTally:
    """TEMPORARY instrument: what the limiter did while this cascade ran.

    Added 2026-12-19 to find whether a faint click heard while moving a slider
    comes from the limiter, measured in the real player on real music rather
    than on test tones. Remove once that is settled.

    `loudest` and `deepest` are ratios to full scale: the highest the filtered
    sound reached before the limiter; the lowest gain it was turned to.
    """

    frames: int = 0
    caught: int = 0
    loudest: float = 0.0
    deepest: float = UNITY_GAIN


def note_curve_change(
    tally: LimiterTally, equalisation: Equalisation, sample_rate: int
) -> None:
    """TEMPORARY: write what the limiter did since the last curve change.

    One diary line per change, on the thread that made the change rather than
    the one playing the sound, so the writing cannot cause a dropout of its
    own. Each line describes the stretch just ended, so the line after the one
    being read says what followed it.
    """
    seconds = tally.frames / sample_rate
    share = PERCENT * tally.caught / tally.frames if tally.frames else 0.0
    diary.note(
        f"equalizer now {list(equalisation.gains_db)}; before it, {seconds:.2f} s "
        f"played, limiter caught {tally.caught} frames ({share:.2f}%), deepest "
        f"{_decibels(tally.deepest):.1f} dB, loudest before the limiter "
        f"{_decibels(tally.loudest):+.1f} dBFS"
    )


def _decibels(ratio: float) -> float:
    """A ratio to full scale in decibels; silence reads as the floor."""
    return DECIBELS_PER_DECADE * math.log10(max(ratio, SILENCE_FLOOR))


class BiquadCascade:
    """A run of second-order sections, plus the memory they carry between blocks."""

    def __init__(
        self,
        sections: tuple[Biquad, ...] = (),
        limiting: Limiting = PLAIN_CEILING,
    ) -> None:
        self._sections = sections
        self._limiting = limiting
        self._memory: list[list[tuple[float, float]]] = []
        self._channels = 0
        self._gain = UNITY_GAIN
        self._held = 0
        self.tally = LimiterTally()

    @property
    def sections(self) -> tuple[Biquad, ...]:
        """The sections being applied; empty when this changes nothing."""
        return self._sections

    def redesigned(
        self, sections: tuple[Biquad, ...], limiting: Limiting
    ) -> BiquadCascade:
        """A cascade for a new curve that carries on from where this one is.

        A slider sends a new curve at every step it is dragged through. A
        cascade built afresh each time starts every band from silence and the
        limiter from no reduction, so the sound jumped at every step: measured
        2026-12-19 at 23 to 150 times the sharpest change in the music itself,
        against none when the state is carried.

        The memory carries over section for section. That holds because
        `cascade` runs every band once any is moved, so two curves at one
        sample rate have the same sections in the same order. The first move
        off a flat curve has nothing to carry and starts from nothing, which
        is what a filter that was not running holds.
        """
        carried = BiquadCascade(sections, limiting)
        if not self._sections:
            return carried
        carried._channels = self._channels
        carried._memory = [list(memory) for memory in self._memory]
        carried._gain, carried._held = self._gain, self._held
        return carried

    def reset(self) -> None:
        """Forget what has been through, which a seek or a new track wants."""
        self._memory = [
            [(0.0, 0.0)] * len(self._sections) for _ in range(self._channels)
        ]
        self._gain = UNITY_GAIN
        self._held = 0

    def _sized_for(self, channels: int) -> None:
        """Give each channel its own memory, once the block says how many."""
        if channels != self._channels:
            self._channels = channels
            self.reset()

    def process(self, block: np.ndarray) -> np.ndarray:
        """The block with every section applied, in one pass over the samples.

        An empty cascade hands the block straight back rather than copying it,
        so a flat equalizer costs nothing at all and an exclusive stream stays
        genuinely bit perfect.
        """
        if not self._sections:
            return block
        self._sized_for(block.shape[1])
        # Gathered in floating point and only then put back into the block's
        # own format: a lifted band goes past full scale before the limiter
        # brings it back, which an integer cannot hold.
        filtered = np.empty(block.shape, dtype="float64")
        for channel in range(block.shape[1]):
            filtered[:, channel] = self._channel(block[:, channel].tolist(), channel)
        limit = self._limit(block.dtype)
        peaks = np.abs(filtered).max(axis=1)
        self.tally.frames += len(peaks)
        self.tally.loudest = max(self.tally.loudest, float(peaks.max()) / limit)
        filtered *= self._limited(peaks.tolist(), limit)
        return np.clip(filtered, -limit, limit).astype(block.dtype)

    def _limited(self, peaks: list[float], limit: float) -> np.ndarray:
        """The gain for each frame, as a column to multiply the block by.

        Each frame past the hold first gives back its share of the reduction
        still held, then is turned down further only if it would still go
        over; catching a peak starts the hold again. Turning down at the frame
        itself rather than ahead of it is what keeps every frame at or under
        the limit with nothing delayed. The gain and the hold carry over to the
        next block, so a block boundary is not heard either.
        """
        gain, held = self._gain, self._held
        release, hold = self._limiting.release, self._limiting.hold
        gains = []
        for peak in peaks:
            if held >= hold:
                gain += (UNITY_GAIN - gain) * release
            else:
                held += 1
            if peak * gain > limit:
                gain = limit / peak
                held = 0
                self.tally.caught += 1
                self.tally.deepest = min(self.tally.deepest, gain)
            gains.append(gain)
        self._gain, self._held = gain, held
        return np.asarray(gains).reshape(-1, 1)

    def _channel(self, samples: list[float], channel: int) -> list[float]:
        """One channel through every section, transposed direct form two.

        That form is chosen for its memory: two numbers a section, updated as
        each sample leaves rather than a window of the samples themselves, so
        what has to be carried between blocks is a pair of floats and not a
        tail of the music.
        """
        memory = self._memory[channel]
        for position, sample in enumerate(samples):
            for index, section in enumerate(self._sections):
                first, second = memory[index]
                out = section.b0 * sample + first
                memory[index] = (
                    section.b1 * sample - section.a1 * out + second,
                    section.b2 * sample - section.a2 * out,
                )
                sample = out
            samples[position] = sample
        return samples

    @staticmethod
    def _limit(dtype: np.dtype) -> float:
        """The largest sample this format holds: where the limiter holds a peak.

        The clip after the limiter is the last resort rather than the plan,
        there for the rounding of a division that lands a hair over. Letting an
        integer overflow on that would turn a loud passage into noise.
        """
        if np.issubdtype(dtype, np.floating):
            return FLOAT_LIMIT
        return float(np.iinfo(dtype).max)
