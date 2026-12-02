"""A stand-in output device that keeps what the engine writes to it.

Here rather than in one suite because the gapless seam and the station feed
both play into it; a device written twice is two devices the day one changes.
"""

from __future__ import annotations

import time

import numpy as np

from stellody.domain.playback import OutputMode, OutputReport, OutputRequest

SHARED_DTYPE = "float32"


class RecordingStream:
    """A stream that keeps what it was written instead of playing it."""

    def __init__(self) -> None:
        self.blocks: list[np.ndarray] = []
        self.starts = 0
        self.stops = 0
        self.closed = False

    def start(self) -> None:
        """Count the start, so a restart across the seam would be visible."""
        self.starts += 1

    def stop(self) -> None:
        """Count the stop, for the same reason."""
        self.stops += 1

    # No buffer to speak of, so the dropout watch never reads this as drained.
    write_available = 0
    # Nothing queued, so the engine counts no buffer in its lead.
    latency = 0.0

    def write(self, block: np.ndarray) -> None:
        """Keep a copy, since the engine reuses the array it hands over."""
        self.blocks.append(np.array(block, copy=True))

    def abort(self, ignore_errors: bool = True) -> None:
        """Nothing to abort; the engine calls this when it stops."""

    def close(self, ignore_errors: bool = True) -> None:
        """Record that the device was given back."""
        self.closed = True

    @property
    def written(self) -> np.ndarray:
        """Everything handed to the device, as one run of frames."""
        if not self.blocks:
            return np.zeros((0, 1), dtype=SHARED_DTYPE)
        return np.concatenate(self.blocks, axis=0)


class PacedRecordingStream(RecordingStream):
    """A recording stream whose write takes as long as the block would play.

    A real device's write blocks until it has room, which is what paces the
    feeder. The plain recording stream returns at once, so a source that
    never ends (a station, padded with silence while starved) is raced through
    in moments; measured, 27 million frames in half a second. Paced, what is
    being written at any moment is what would be heard then.
    """

    def __init__(self, sample_rate: int) -> None:
        super().__init__()
        self._sample_rate = sample_rate

    def write(self, block: np.ndarray) -> None:
        """Keep the block, then take as long as it lasts."""
        super().write(block)
        time.sleep(block.shape[0] / self._sample_rate)


def recording_opener(
    stream: RecordingStream, depth: int | None = None, dtype: str = SHARED_DTYPE
):
    """An opener handing back the recording stream, in open_output's shape.

    The report states `depth` where given, else the depth asked for; a shared
    stream reports the mixer's depth whatever was asked, which a request
    stating none (a station) needs.
    """

    def open_it(request: OutputRequest, device: int | None):
        report = OutputReport(
            request=request,
            mode=OutputMode.SHARED,
            sample_rate=request.sample_rate,
            bit_depth=request.bit_depth if depth is None else depth,
        )
        return stream, report, dtype

    return open_it
