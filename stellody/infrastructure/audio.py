"""The audio engine: one feeder thread writing blocks into a WASAPI stream.

Blocking writes are what make this simple. The stream applies the back pressure,
so the feeder needs no clock of its own and no timing arithmetic: it reads a
block, writes it and blocks until the device has room, which is exactly the
pacing wanted. Nothing here schedules anything.

Each load builds a whole new session (reader, stream, thread) and stopping tears
that session down, so no state is shared between one track and the next and a
transport command can never reach a half replaced engine.

A gapless transition is the one thing that crosses a track boundary without a
new session, because it has to: the only thing awake at the seam is the feeder
thread, halfway through a run of blocking writes. Nothing can be asked and
nothing can be loaded there, so the follower is opened while the current track
is still playing and the feeder reads straight on into it. The stream is never
stopped, so the device is handed one unbroken run of blocks.
"""

from __future__ import annotations

import threading
from collections.abc import Callable

import numpy as np
import sounddevice

from stellody.domain.equalising import (
    Biquad,
    Equalisation,
    Limiting,
    cascade,
    limiting,
)
from stellody.domain.outputs import OutputDevice
from stellody.domain.playback import (
    SILENT_VOLUME,
    UNITY_VOLUME,
    OutputReport,
    OutputRequest,
)
from stellody.domain.track import TrackSource
from stellody.infrastructure.buffering import BLOCK_FRAMES
from stellody.infrastructure.decode import AudioSource, DecodeError, open_source
from stellody.infrastructure.dropouts import DropoutWatch
from stellody.infrastructure.filtering import BiquadCascade, note_curve_change
from stellody.infrastructure.metering import Meter
from stellody.infrastructure.output_list import (
    NamedOpener,
    NamedRates,
    named_rates,
    open_named,
)
from stellody.infrastructure.session import Session, as_delivered, opened_to_fit
from stellody.infrastructure.session_readings import SessionReadings

# A station decodes to floats, which only a shared stream takes as they are.
LIVE_TYPE_REFUSED = "a station plays only through a shared stream, not {dtype}"


def _nobody() -> None:
    """Tell nobody: an engine nothing has asked to hear of an interruption."""


class WasapiPlayback(SessionReadings):
    """A PlaybackPort over sounddevice. The only class that touches a device.

    Volume is applied in software, so any level below unity is a deliberate
    alteration of the samples. At unity nothing multiplies the block at all,
    which is what lets an exclusive stream stay genuinely bit perfect.
    """

    def __init__(
        self,
        device: OutputDevice | None = None,
        block_frames: int = BLOCK_FRAMES,
        opener: NamedOpener = open_named,
        dropouts: DropoutWatch | None = None,
        rates: NamedRates = named_rates,
    ) -> None:
        self._rates = rates
        self._device = device
        self._block_frames = block_frames
        self._opener = opener
        self._volume = UNITY_VOLUME
        self._equalisation = Equalisation()
        self._session: Session | None = None
        # Held across every change to the stream: an open, a start, a stop, a
        # close. Listing the devices again frees every stream PortAudio holds,
        # so it must never run while another thread is part way through one.
        # Measured 2026-12-08: a close in progress on the station's thread
        # while the window's thread listed again, then a write into freed
        # memory inside Pa_CloseStream (`test_device_relisting.py`). Re-entrant, since a
        # load stops what it replaces first.
        self._changing = threading.RLock()
        self._interrupting: Callable[[], None] = _nobody
        self._closed = False
        self._meter = Meter(block_frames)
        self.dropouts = DropoutWatch() if dropouts is None else dropouts

    @property
    def exclusive_rates(self) -> tuple[int, ...] | None:
        """Rates this device takes exclusively; None where unknown.

        Asked of the device this player would open rather than of the
        system's, so a listener who has moved their output gets the
        answer for where the music is actually going.

        Never waits: while another thread is changing the stream the answer
        is None, unknown, which stands nothing down.
        """
        if not self._changing.acquire(blocking=False):
            return None
        try:
            return self._rates(self._device, self._session is not None)
        finally:
            self._changing.release()

    def when_interrupted(self, told: Callable[[], None]) -> None:
        """Have `told` called the moment a stream's device goes away.

        Called on the feeder's thread, so `told` must be safe there; a Qt
        signal's emit is. The write fails before the system says the device
        has gone, so this is the first word of it there is.
        """
        self._interrupting = told

    def use_device(self, device: OutputDevice | None) -> None:
        """Open later streams on `device`; None is the system default."""
        self._device = device

    def load(self, source: TrackSource, request: OutputRequest) -> OutputReport:
        """Open `source` on a device and report what was actually opened."""
        with self._changing:
            self.stop()
            stream, report, dtype = self._opener(request, self._device)
            try:
                reader = opened_to_fit(source, dtype, report.request.channels)
            except Exception:
                stream.close()
                raise
            delivered = as_delivered(report, reader, dtype)
            return self._begin(reader, stream, delivered, dtype)

    def load_live(self, reader: AudioSource, request: OutputRequest) -> OutputReport:
        """Feed a source already open, a station, exactly as a track is fed.

        The station is connected first, since its rate is known only then;
        the device is opened for it afterwards. Everything after the read is
        the path every track takes (RADIO.md FR-R24).
        """
        with self._changing:
            self.stop()
            stream, report, dtype = self._opener(request, self._device)
            if dtype != reader.dtype:
                stream.close()
                raise DecodeError(LIVE_TYPE_REFUSED.format(dtype=dtype))
            return self._begin(reader, stream, report, dtype)

    def _begin(
        self,
        reader: AudioSource,
        stream: sounddevice.OutputStream,
        report: OutputReport,
        dtype: str,
    ) -> OutputReport:
        """Start a session feeding `reader` into `stream`; the report back."""
        session = Session(
            reader=reader,
            stream=stream,
            report=report,
            dtype=dtype,
            filtering=self._designed_for(reader.sample_rate),
            buffer_frames=round(stream.latency * reader.sample_rate),
        )
        self._meter.open_for(reader.sample_rate)
        session.thread = threading.Thread(
            target=self._feed, args=(session,), name="stellody-feeder", daemon=True
        )
        self._session = session
        session.thread.start()
        return report

    def play(self) -> None:
        """Start or resume. Does nothing when no source is loaded."""
        with self._changing:
            session = self._session
            if session is None or session.finished.is_set() or session.failure:
                return
            session.stream.start()
            # Read on the stream's first start only, when nothing is queued
            # yet. A queue survives a stop: measured 374 frames free on a
            # restart against 8633 on a fresh start, which read as a far
            # smaller buffer.
            if session.capacity is None:
                session.capacity = session.stream.write_available
            self.dropouts.started(session.capacity)
            session.resume.set()

    def pause(self) -> None:
        """Hold position without releasing the device."""
        with self._changing:
            session = self._session
            if session is None:
                return
            session.resume.clear()
            session.stream.stop()

    def stop(self) -> None:
        """End playback and release the device."""
        with self._changing:
            session = self._session
            self._session = None
            if session is None:
                return
            session.end()

    def seek(self, frame: int) -> None:
        """Move to a frame offset within the loaded source, clamped to it."""
        session = self._session
        if session is None:
            return
        with session.lock:
            session.reader.seek(frame)
            session.filtering.reset()
        session.finished.clear()

    def queue_next(self, source: TrackSource | None) -> bool:
        """Open what follows now, so the feeder never waits at the seam.

        A source whose shape the open stream cannot carry is refused rather
        than joined badly: the stream was opened for one rate and one channel
        count; writing anything else into it would be worse than the gap
        it was meant to avoid. So is one the open report does not describe;
        `Session.joins` holds the rule.
        """
        session = self._session
        if session is None:
            return False
        session.drop_follower()
        if source is None:
            return False
        try:
            candidate = open_source(source, dtype=session.dtype)
        except DecodeError:
            return False
        with session.lock:
            joins = session.joins(candidate)
            if joins:
                session.follower = candidate
        if not joins:
            candidate.close()
        return joins

    def _design(self, sample_rate: int) -> tuple[tuple[Biquad, ...], Limiting]:
        """The sections and the limiter this sample rate needs."""
        return cascade(self._equalisation, sample_rate), limiting(sample_rate)

    def _designed_for(self, sample_rate: int) -> BiquadCascade:
        """The equalizer as this sample rate needs it, starting from silence."""
        return BiquadCascade(*self._design(sample_rate))

    def set_equalisation(self, equalisation: Equalisation) -> None:
        """Set the curve, redesigning it for whatever is open right now.

        The coefficients depend on the sample rate, so they cannot be
        worked out until a stream is open; the curve is kept here so that
        one chosen before anything is loaded still applies to whatever is
        loaded next, exactly as the volume does. A curve changed while
        playing carries on from the running filter rather than starting over,
        so a dragged slider does not click at every step.
        """
        self._equalisation = equalisation
        session = self._session
        if session is None:
            return
        with session.lock:
            rate = session.reader.sample_rate
            note_curve_change(session.filtering.tally, equalisation, rate)
            session.filtering = session.filtering.redesigned(*self._design(rate))

    @property
    def levels(self) -> tuple[float, ...]:
        """The bands as they were last measured; silence when nothing is on."""
        return self._meter.levels

    def set_visualising(self, on: bool) -> None:
        """Start or stop measuring what goes out; see `metering.py`."""
        session = self._session
        rate = None if session is None else session.reader.sample_rate
        self._meter.set_visualising(on, rate)

    def set_volume(self, level: float) -> None:
        """Set output gain, where 0.0 is silence and 1.0 is unattenuated."""
        self._volume = min(max(SILENT_VOLUME, level), UNITY_VOLUME)

    def close(self) -> None:
        """Release every resource. The port is unusable afterwards."""
        self.stop()
        self._closed = True

    def _scaled(self, block: np.ndarray, dtype: str) -> np.ndarray:
        """The block at the current volume, untouched when that is unity."""
        if self._volume == UNITY_VOLUME:
            return block
        return (block * self._volume).astype(dtype)

    def _feed(self, session: Session) -> None:
        """Read and write blocks until the track ends or the session is torn down.

        Anything going wrong that `_feed_block` does not expect ends the feeder
        with the reason kept, never with the thread dying alone. Found by the
        audit of 2026-10-03: a write the device refused for a reason nothing
        here caught killed the thread, while the session still read as playing,
        so the position froze and the queue never moved on. Now the track is
        held and `failure` says why, which the transport reports and moves on
        from, as it does any other track that will not play.
        """
        while True:
            session.resume.wait()
            if session.cancel.is_set():
                return
            try:
                self._feed_block(session)
            except Exception as error:  # noqa: BLE001 - kept and reported
                session.failure = str(error) or type(error).__name__
                session.resume.clear()
                return

    def _feed_block(self, session: Session) -> None:
        """Read one block and write it; mark the ending where there is none."""
        self.dropouts.reading()
        with session.lock:
            block = session.reader.read(self._block_frames)
            if len(block) == 0 and session.follower is not None:
                # The seam. No stop, no reopen and no silence written:
                # the very next write carries the following track.
                session.reader.close()
                session.reader = session.follower
                session.follower = None
                session.crossings += 1
                block = session.reader.read(self._block_frames)
            filtering = session.filtering
        if len(block) == 0:
            session.finished.set()
            session.resume.clear()
            return
        try:
            self.dropouts.shaping()
            shaped = filtering.process(block)
            self.dropouts.writing(
                session.stream.write_available,
                len(block),
                session.reader.frame - len(block),
                session.reader.sample_rate,
            )
            session.stream.write(session.fitted(self._scaled(shaped, session.dtype)))
            self.dropouts.written()
            self._meter.measure(shaped)
        except sounddevice.PortAudioError:
            # A write that fails while nothing is meant to be playing is a
            # pause landing on this thread, not a track ending. `pause`
            # clears the resume before it stops the stream, so a feeder
            # already past its wait writes into a stream that has just
            # been stopped and PortAudio refuses it. Calling that an
            # ending is what made a paused track unresumable: `play`
            # declines to start a finished session, so the press did
            # nothing. The poll then gave the device back, which left the
            # press after it reloading the track from its beginning.
            # The block in hand is dropped rather than kept, being the one
            # the device was refusing anyway.
            if not session.resume.is_set():
                return
            # Still meant to be playing, so the device went: headphones
            # switched off, measured 2026-09-19. Not an ending, which moved
            # the queue on; interrupted, held where it was for the
            # transport to reopen wherever there is to play to.
            session.interrupted = True
            session.resume.clear()
            self._interrupting()
