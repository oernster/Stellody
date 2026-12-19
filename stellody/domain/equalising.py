"""Designing the filter the equalizer applies, apart from applying it.

Ten bands at the ISO octave centres, each a peaking filter that lifts or cuts
around its own frequency and leaves the rest of the spectrum alone. What a band
DOES is pure arithmetic over the sample rate, so it is worked out here and
handed to the engine as coefficients; the engine multiplies samples and knows
nothing about frequencies.

**A flat curve is left OUT, not applied at unity.** A peaking filter at nought
decibels is exactly the identity, so a curve with every band at nought runs no
filter at all: a flat equalizer costs nothing whatever in the signal path
rather than merely little, which is what the milestone asked for. Once any band
is moved, every band runs, those at nought included; a slider dragged through
nought then never adds or drops a section mid-stream, which clicked.

**A lift is heard as a lift.** A band raised by six decibels makes its own
frequencies six decibels louder and leaves the rest where they were. A record
mastered to the ceiling has nowhere to go when a band raises it; the engine's
limiter catches those moments as they happen rather than turning the whole
record down in advance. How quickly it lets go afterwards is worked out here,
since that too is arithmetic over the sample rate.

The arithmetic is the Audio EQ Cookbook's, hand rolled rather than taken from
scipy: it is a dozen lines that belong in the domain and can be tested without
an audio device, against tens of megabytes added to the packaged build.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass

# The ISO octave centres. Ten of them, which is what a listener expects to see
# and what an octave-wide filter divides the audible range into.
BAND_FREQUENCIES = (31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)
BAND_COUNT = len(BAND_FREQUENCIES)

# One octave wide, which is the spacing of the bands themselves, so neighbours
# meet rather than leaving a dip or piling up between them.
OCTAVE_Q = math.sqrt(2.0)

FLAT_DB = 0.0
MAXIMUM_GAIN_DB = 12.0
MINIMUM_GAIN_DB = -MAXIMUM_GAIN_DB

# A band at or above half the sample rate has no frequency to act on, so it is
# dropped rather than designed: the arithmetic divides by nothing there.
NYQUIST_DIVISOR = 2

UNITY_GAIN = 1.0

# How long the limiter takes to let go once its hold is over: the time for the
# remaining reduction to fall to about a third. Short enough that a quiet
# passage after a loud one is not held down; a judgement within the usual range
# for a peak limiter, not a measurement. The hold, not this, is what stops it
# chasing the cycles of a bass note.
LIMITER_RELEASE_SECONDS = 0.2

_DECIBEL_ROOT = 40.0
_SEPARATOR = ","


@dataclass(frozen=True, slots=True)
class Biquad:
    """One second-order section, already normalised by its own `a0`.

    Normalising here rather than in the engine keeps the division in the layer
    that can be tested without a device; the hot loop is left with nothing
    but multiplications and additions.
    """

    b0: float
    b1: float
    b2: float
    a1: float
    a2: float


@dataclass(frozen=True, slots=True)
class Equalisation:
    """What each band is set to, plus whether the whole thing is switched on.

    The switch is kept apart from the gains so that turning the equalizer off
    does not throw away the curve somebody set up: it comes back as it was.
    """

    gains_db: tuple[float, ...] = (FLAT_DB,) * BAND_COUNT
    enabled: bool = False

    def __post_init__(self) -> None:
        if len(self.gains_db) != BAND_COUNT:
            raise ValueError(f"an equalisation needs {BAND_COUNT} bands")
        for gain in self.gains_db:
            if not MINIMUM_GAIN_DB <= gain <= MAXIMUM_GAIN_DB:
                raise ValueError(f"a band cannot be set to {gain} decibels")

    @property
    def flat(self) -> bool:
        """Whether it would change nothing, so nothing need be done at all."""
        return not self.enabled or all(gain == FLAT_DB for gain in self.gains_db)

    def with_band(self, band: int, gain_db: float) -> Equalisation:
        """The same settings with one band moved to a new gain."""
        moved = list(self.gains_db)
        moved[band] = gain_db
        return Equalisation(gains_db=tuple(moved), enabled=self.enabled)

    def switched(self, enabled: bool) -> Equalisation:
        """The same curve, switched on or off without being forgotten."""
        return Equalisation(gains_db=self.gains_db, enabled=enabled)

    def levelled(self) -> Equalisation:
        """The same switch with every band back at nought."""
        return Equalisation(enabled=self.enabled)


def peaking(
    frequency: int,
    gain_db: float,
    sample_rate: int,
    q: float = OCTAVE_Q,
) -> Biquad:
    """The peaking section for one band, from the Audio EQ Cookbook.

    A lift and a cut of the same size are reciprocals of each other, which is
    why the gain enters as a square root: `A` multiplies the numerator and
    divides the denominator, so undoing a boost is the same filter inverted
    rather than a differently shaped one.
    """
    amplitude = 10.0 ** (gain_db / _DECIBEL_ROOT)
    angle = 2.0 * math.pi * frequency / sample_rate
    alpha = math.sin(angle) / (2.0 * q)
    cosine = math.cos(angle)
    a0 = 1.0 + alpha / amplitude
    return Biquad(
        b0=(1.0 + alpha * amplitude) / a0,
        b1=(-2.0 * cosine) / a0,
        b2=(1.0 - alpha * amplitude) / a0,
        a1=(-2.0 * cosine) / a0,
        a2=(1.0 - alpha / amplitude) / a0,
    )


def response(sections: tuple[Biquad, ...], frequency: float, sample_rate: int) -> float:
    """How much the sections together multiply `frequency` by.

    The transfer function evaluated on the unit circle, which is the only
    honest way to ask what a set of coefficients actually does.
    """
    z = cmath.exp(-1j * 2.0 * math.pi * frequency / sample_rate)
    gain = UNITY_GAIN
    for section in sections:
        numerator = section.b0 + section.b1 * z + section.b2 * z * z
        denominator = UNITY_GAIN + section.a1 * z + section.a2 * z * z
        gain *= abs(numerator / denominator)
    return gain


def cascade(equalisation: Equalisation, sample_rate: int) -> tuple[Biquad, ...]:
    """The sections worth running, exactly as designed.

    None at all when nothing below half the sample rate is moved: the curve
    is the identity there, so leaving it out is the same answer for nothing.
    Otherwise one for every band below half the rate, those at nought
    included. Dropping a band at nought gave the same answer while the curve
    stood still; a slider dragged through nought then added and dropped its
    section mid-stream, throwing away what it held: measured 2026-12-19 at
    about eight times the sharpest change in the music, against none with
    the section kept. A band at or above half the rate is always dropped,
    since there is nothing up there for it to act on.

    Nothing is turned down to make room for a lift. That was tried after a
    curve lifting 31 Hz by eight decibels took Bicep's Saku, mastered to 0.966,
    to 2.3 times full scale (reported 2026-09-15 as static at the same moments
    on every play). Turning the whole curve down by its lift stopped the
    static; it also meant a raised band came out no louder than before while
    everything else fell by the full amount, reported 2026-12-19 as the whole
    sound quietening. The engine's limiter answers the static instead.
    """
    if equalisation.flat:
        return ()
    highest = sample_rate / NYQUIST_DIVISOR
    reachable = tuple(
        (frequency, gain)
        for frequency, gain in zip(BAND_FREQUENCIES, equalisation.gains_db)
        if frequency < highest
    )
    if all(gain == FLAT_DB for _, gain in reachable):
        return ()
    return tuple(peaking(frequency, gain, sample_rate) for frequency, gain in reachable)


@dataclass(frozen=True, slots=True)
class Limiting:
    """How the engine's limiter lets go once it has turned a peak down.

    `hold` is how many frames the reduction is kept unchanged after the last
    peak it caught; `release` is the share of what is still held that it gives
    back each frame after that. The default lets go of everything at once,
    which is a plain ceiling with no memory.
    """

    release: float = UNITY_GAIN
    hold: int = 0


def limiting(sample_rate: int) -> Limiting:
    """The limiter as this sample rate needs it, the same in seconds at any rate.

    The hold is one whole cycle of the lowest band. Measured 2026-12-19 on a
    31 Hz tone mastered to 0.966 and lifted twelve decibels: letting go between
    crests made the limiter clamp again on the rising edge of every one,
    leaving 4.95% distortion; holding across a cycle keeps one steady
    reduction for a steady note. The release is one step of an exponential
    return to unity with a time constant of `LIMITER_RELEASE_SECONDS`.
    """
    return Limiting(
        release=UNITY_GAIN
        - math.exp(-UNITY_GAIN / (LIMITER_RELEASE_SECONDS * sample_rate)),
        hold=math.ceil(sample_rate / BAND_FREQUENCIES[0]),
    )


def as_text(equalisation: Equalisation) -> str:
    """The whole setting as one string, for somewhere that stores strings."""
    return _SEPARATOR.join(str(gain) for gain in equalisation.gains_db)


def from_text(text: str, enabled: bool) -> Equalisation:
    """The setting that string held; a flat one when it holds anything else.

    Anything unreadable reads as flat rather than raising, since a stored
    setting that has been meddled with should cost a listener their curve
    rather than their player.
    """
    try:
        gains = tuple(float(part) for part in text.split(_SEPARATOR))
        return Equalisation(gains_db=gains, enabled=enabled)
    except ValueError:
        return Equalisation(enabled=enabled)
