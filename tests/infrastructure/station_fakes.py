"""Hand-written stand-ins for a station's connection (RADIO.md section 12).

Shared by the live reader's suite and the engine's, so a fake stream is written
once. No network: a `FakeStream` hands out the blocks it was given, then ends
or raises as told; `ScriptedConnect` answers each connection in turn.
"""

from __future__ import annotations

import threading
import time

import numpy as np

RATE = 48000
STEREO = 2
BLOCK = 4800
SETTLE_S = 5.0
POLL_S = 0.005


def blocks(count: int, value: float = 0.25, channels: int = STEREO) -> list:
    """`count` blocks of one steady sample value."""
    return [np.full((BLOCK, channels), value, dtype="float32") for _ in range(count)]


def tone_blocks(count: int, hz: float, level: float = 0.25) -> list:
    """`count` blocks of one continuous stereo sine, phase carried across."""
    frames = np.arange(count * BLOCK) / RATE
    wave = (level * np.sin(2 * np.pi * hz * frames)).astype("float32")
    both = np.repeat(wave.reshape(-1, 1), STEREO, axis=1)
    return [both[start : start + BLOCK] for start in range(0, len(both), BLOCK)]


class FakeStream:
    """One connection: its blocks, then an end, a raise or a hold."""

    def __init__(
        self,
        handed: list,
        rate: int = RATE,
        channels: int = STEREO,
        then: BaseException | None = None,
        hold: bool = False,
        titles: tuple[str, ...] = (),
    ) -> None:
        self.handed = handed
        self.sample_rate = rate
        self.channels = channels
        self.then = then
        self.titles = titles
        self.heard = None
        self.closed = threading.Event()
        self.interrupted = threading.Event()
        self.closed_on: threading.Thread | None = None
        self._hold = hold

    def __iter__(self):
        for title in self.titles:
            self.heard(title)
        yield from self.handed
        if self._hold:
            self.interrupted.wait(SETTLE_S)
            return
        if self.then is not None:
            raise self.then

    def interrupt(self) -> None:
        self.interrupted.set()

    def close(self) -> None:
        self.closed_on = threading.current_thread()
        self.closed.set()


class ScriptedConnect:
    """Answers each connection with the next outcome; the last repeats."""

    def __init__(self, *outcomes) -> None:
        self.outcomes = list(outcomes)
        self.addresses: list[str] = []

    def __call__(self, address: str, heard):
        self.addresses.append(address)
        outcome = self.outcomes[min(len(self.addresses), len(self.outcomes)) - 1]
        if isinstance(outcome, BaseException):
            raise outcome
        outcome.heard = heard
        return outcome


class FakeClock:
    """A clock that moves only when a pause moves it."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class FakePause:
    """A wait that takes no time: records the delay and moves the clock."""

    def __init__(self, clock: FakeClock) -> None:
        self.clock = clock
        self.delays: list[float] = []

    def __call__(self, seconds: float) -> bool:
        self.delays.append(seconds)
        self.clock.now += seconds
        return True


def settle(condition, limit_s: float = SETTLE_S) -> None:
    """Wait until `condition()` holds; fail the test if it never does."""
    deadline = time.monotonic() + limit_s
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(POLL_S)
    raise AssertionError("the reader never reached the state waited for")
