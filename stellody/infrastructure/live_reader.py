"""A station's sound, buffered on a thread of its own (RADIO.md section 12).

The engine's feeder reads every source under the session lock, which the
window's poll also takes to ask the position. A file answers a read at once; a
station answers when the internet does. So the network is kept off that path
entirely: a thread here connects, decodes into a buffer and connects again
when the stream drops, while `read` only ever takes what the buffer holds,
padded with silence when it holds too little. It never waits.

It presents the same surface as the two file readers (`AudioSource` in
`decode.py`), so the engine feeds it through the equalizer, the volume, the
meter and the device with no notion that it is live.

**No machinery here can reach the network.** The connection is made by the
`connect` function it is handed (`station_stream.connect` in the application);
a test hands in a stream of its own. Time and the waiting between attempts are
handed in too, so the reconnect schedule is exercised without a clock.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable, Iterator
from types import TracebackType
from typing import Protocol, Self

import numpy as np

from stellody.domain.streaming import (
    BUFFER_CEILING_S,
    PREBUFFER_S,
    NowPlaying,
    StreamState,
    frames_in,
    now_playing_from,
    reconnect_delay,
)

LIVE_DTYPE = "float32"
# A station states no depth; what arrives is lossy and decoded to floats.
NO_STATED_DEPTH = 0
# How long a full buffer waits for room before asking again whether to stop.
ROOM_WAIT_S = 0.25
# How long closing waits for the thread to notice.
JOIN_TIMEOUT_S = 2.0
CHANGED_FORMAT = "the station changed its sample rate or channels mid stream"


class PcmStream(Protocol):
    """One connection's decoded sound: its shape, then blocks until it ends."""

    @property
    def sample_rate(self) -> int:
        """Frames a second."""

    @property
    def channels(self) -> int:
        """Channels per frame."""

    def __iter__(self) -> Iterator[np.ndarray]:
        """Float blocks shaped (frames, channels) until the stream ends."""

    def interrupt(self) -> None:
        """Ask the blocks to end soon; frees nothing, so safe from any thread."""

    def close(self) -> None:
        """Let go of the connection; only from the thread iterating it."""


Connect = Callable[[str, Callable[[str], None]], PcmStream]
Pause = Callable[[float], bool]


class LiveReader:
    """A station as an `AudioSource`: buffered, reconnecting, never blocking."""

    def __init__(
        self,
        address: str,
        connect: Connect,
        clock: Callable[[], float] = time.monotonic,
        pause: Pause | None = None,
    ) -> None:
        self._address = address
        self._connect = connect
        self._clock = clock
        self._stopping = threading.Event()
        self._pause = pause if pause is not None else self._wait_unless_stopped
        self._lock = threading.Condition()
        self._blocks: deque[np.ndarray] = deque()
        self._held = 0
        self._delivered = 0
        self._rate = 0
        self._channels = 0
        self._state = StreamState.CONNECTING
        self._failure = ""
        self._now_playing: NowPlaying | None = None
        self._current: PcmStream | None = None
        self._thread = threading.Thread(
            target=self._run, name="stellody-station", daemon=True
        )

    def start(self) -> None:
        """Begin connecting on the reader's own thread."""
        self._thread.start()

    def wait_until_ready(self, timeout_s: float) -> bool:
        """Whether the stream went live within `timeout_s`."""
        with self._lock:
            self._lock.wait_for(
                lambda: self._state is not StreamState.CONNECTING, timeout_s
            )
            return self._state is StreamState.LIVE

    @property
    def state(self) -> StreamState:
        """Where the connection stands."""
        with self._lock:
            return self._state

    @property
    def failure(self) -> str:
        """Why the last connection ended; empty while none has."""
        with self._lock:
            return self._failure

    @property
    def now_playing(self) -> NowPlaying | None:
        """What the stream last said is playing; None until it says."""
        with self._lock:
            return self._now_playing

    @property
    def sample_rate(self) -> int:
        """The stream's rate; nought until it has connected."""
        return self._rate

    @property
    def channels(self) -> int:
        """The stream's channels; nought until it has connected."""
        return self._channels

    @property
    def bit_depth(self) -> int:
        """No stated depth: a station is lossy."""
        return NO_STATED_DEPTH

    @property
    def floating(self) -> bool:
        """Always floating point samples."""
        return True

    @property
    def dtype(self) -> str:
        """The sample type handed back."""
        return LIVE_DTYPE

    @property
    def frame(self) -> int:
        """Frames handed out so far."""
        return self._delivered

    @property
    def frame_count(self) -> int:
        """A live stream has no length; it is always as long as it has played."""
        return self._delivered

    def seek(self, frame: int) -> None:
        """A live stream cannot be moved within; nothing happens."""

    def read(self, frames: int) -> np.ndarray:
        """Up to `frames` frames now, padded with silence; empty once it has ended.

        Never waits: this runs under the engine's session lock (FR-R25).
        """
        with self._lock:
            ended = self._state in (StreamState.FAILED, StreamState.STOPPED)
            if ended and not self._held:
                return np.zeros((0, max(self._channels, 1)), dtype=LIVE_DTYPE)
            taken = self._take(frames)
            self._lock.notify_all()
        self._delivered += frames
        if taken.shape[0] == frames:
            return taken
        silence = np.zeros((frames - taken.shape[0], self._channels), LIVE_DTYPE)
        return np.concatenate((taken, silence))

    def close(self) -> None:
        """Stop connecting and let go of the connection. Safe more than once."""
        self._stopping.set()
        with self._lock:
            current = self._current
            if self._state is not StreamState.FAILED:
                self._state = StreamState.STOPPED
            # A stopped station hands out nothing more, buffered or not.
            self._blocks.clear()
            self._held = 0
            self._lock.notify_all()
        if current is not None:
            # Asked to end, never closed from here: the decoder belongs to the
            # station's thread, which closes it in `_play_one_connection`.
            # Measured: closing it from this thread mid decode ended the
            # whole process with exit code 3.
            current.interrupt()
        if self._thread.is_alive() and self._thread is not threading.current_thread():
            self._thread.join(JOIN_TIMEOUT_S)

    def __enter__(self) -> Self:
        """Support use as a context manager."""
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close however the block ends."""
        self.close()

    def _run(self) -> None:
        """Connect, play out, then connect again on the schedule until told not to.

        Every failure is caught here: a thread of ours dying would leave a
        station that reads as connecting forever. Each one is kept as the
        reason and answered by the schedule, which ends in FAILED.
        """
        attempt = 0
        dropped_at = self._clock()
        while not self._stopping.is_set():
            if self._play_one_connection():
                attempt = 0
                dropped_at = self._clock()
            if self._stopping.is_set() or self.state is StreamState.FAILED:
                return
            delay = reconnect_delay(attempt, self._clock() - dropped_at)
            if delay is None:
                self._become(StreamState.FAILED)
                return
            self._become_waiting()
            attempt += 1
            if not self._pause(delay):
                return

    def _play_one_connection(self) -> bool:
        """One connection played until it ends; whether any sound came of it."""
        try:
            stream = self._connect(self._address, self._heard_title)
        except Exception as error:  # noqa: BLE001 - kept and answered
            self._fail_softly(error)
            return False
        if not self._takes(stream):
            stream.close()
            return False
        heard = False
        try:
            with self._lock:
                self._current = stream
            for block in stream:
                if self._stopping.is_set():
                    break
                heard = True
                self._keep(block)
        except Exception as error:  # noqa: BLE001 - kept and answered
            self._fail_softly(error)
        finally:
            with self._lock:
                self._current = None
            stream.close()
        return heard

    def _takes(self, stream: PcmStream) -> bool:
        """Whether this connection's shape is the one the device was opened for."""
        if not self._rate:
            self._rate, self._channels = stream.sample_rate, stream.channels
            return True
        if (stream.sample_rate, stream.channels) == (self._rate, self._channels):
            return True
        with self._lock:
            self._failure = CHANGED_FORMAT
        self._become(StreamState.FAILED)
        return False

    def _keep(self, block: np.ndarray) -> None:
        """Hold a decoded block, waiting for room while the buffer is full."""
        ceiling = frames_in(BUFFER_CEILING_S, self._rate)
        with self._lock:
            while self._held >= ceiling and not self._stopping.is_set():
                self._lock.wait(ROOM_WAIT_S)
            self._blocks.append(block.astype(LIVE_DTYPE, copy=False))
            self._held += block.shape[0]
            ready = self._held >= frames_in(PREBUFFER_S, self._rate)
            if self._state is not StreamState.LIVE and (
                ready or self._state is StreamState.RECONNECTING
            ):
                self._state = StreamState.LIVE
                self._lock.notify_all()

    def _take(self, frames: int) -> np.ndarray:
        """Up to `frames` frames out of the buffer. Called with the lock held."""
        collected: list[np.ndarray] = []
        gathered = 0
        while gathered < frames and self._blocks:
            block = self._blocks[0]
            room = frames - gathered
            if block.shape[0] <= room:
                collected.append(self._blocks.popleft())
            else:
                collected.append(block[:room])
                self._blocks[0] = block[room:]
            gathered += collected[-1].shape[0]
        self._held -= gathered
        if not collected:
            return np.zeros((0, self._channels), dtype=LIVE_DTYPE)
        return np.concatenate(collected)

    def _heard_title(self, raw: str) -> None:
        """Keep what the stream says is playing."""
        with self._lock:
            self._now_playing = now_playing_from(raw)

    def _fail_softly(self, error: Exception) -> None:
        """Keep the reason a connection ended; the schedule decides what next."""
        with self._lock:
            self._failure = str(error) or type(error).__name__

    def _become(self, state: StreamState) -> None:
        """Move to `state` unless the reader has been closed."""
        with self._lock:
            if self._state is not StreamState.STOPPED:
                self._state = state
            self._lock.notify_all()

    def _become_waiting(self) -> None:
        """Connecting while it has never played; reconnecting once it has."""
        with self._lock:
            if self._state is StreamState.LIVE:
                self._state = StreamState.RECONNECTING

    def _wait_unless_stopped(self, seconds: float) -> bool:
        """Wait, waking early on close; False when closed."""
        return not self._stopping.wait(seconds)


class LiveStations:
    """A StationOpener: each station a `LiveReader` over the given `connect`."""

    def __init__(self, connect: Connect) -> None:
        self._connect = connect

    def open(self, address: str) -> LiveReader:
        """The station, already connecting on its own thread."""
        reader = LiveReader(address, self._connect)
        reader.start()
        return reader
