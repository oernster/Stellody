"""What the open session says about itself, read by the engine's callers.

Split out of `audio.py` when the station feed joined it and the engine reached
the band below the line cap. The seam: these only READ the session the engine
holds; none of them starts, stops or feeds anything. A mixin, so the engine's
callers keep asking the engine itself.
"""

from __future__ import annotations

from stellody.domain.playback import OutputReport, PlaybackPosition, PlaybackState
from stellody.infrastructure.session import Session


class SessionReadings:
    """Readings of the open session; needs `_session` and `_block_frames`."""

    _session: Session | None
    _block_frames: int

    @property
    def state(self) -> PlaybackState:
        """Where the transport is right now."""
        session = self._session
        if session is None:
            return PlaybackState.STOPPED
        if session.resume.is_set() and not session.finished.is_set():
            return PlaybackState.PLAYING
        return PlaybackState.PAUSED

    @property
    def finished(self) -> bool:
        """Whether the loaded source has played all the way through."""
        session = self._session
        return session is not None and session.finished.is_set()

    @property
    def interrupted(self) -> bool:
        """Whether the open stream stopped because its device went away."""
        session = self._session
        return session is not None and session.interrupted

    @property
    def failure(self) -> str:
        """Why the open stream stopped by itself; empty while nothing went wrong."""
        session = self._session
        return "" if session is None else session.failure

    @property
    def report(self) -> OutputReport | None:
        """What the open stream actually delivers; None when nothing is loaded."""
        session = self._session
        return None if session is None else session.report

    @property
    def crossings(self) -> int:
        """How many lined-up sources the feeder has run into by itself."""
        session = self._session
        if session is None:
            return 0
        with session.lock:
            return session.crossings

    @property
    def lead_frames(self) -> int:
        """How far the decode runs ahead of the speakers, in frames.

        One block in hand, plus whatever the device keeps queued. The queue
        was 23 ms and left out; asked for two blocks it is about 195 ms,
        which the position and the pictures would otherwise run ahead by.
        """
        session = self._session
        queued = 0 if session is None else session.buffer_frames
        return self._block_frames + queued

    def position(self) -> PlaybackPosition | None:
        """How far the DECODE has reached; None when nothing is loaded."""
        session = self._session
        if session is None:
            return None
        with session.lock:
            frame = session.reader.frame
            frame_count = session.reader.frame_count
            sample_rate = session.reader.sample_rate
        return PlaybackPosition(
            frame=frame, frame_count=frame_count, sample_rate=sample_rate
        )
