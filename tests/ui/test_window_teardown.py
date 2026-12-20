"""A test's window goes only once the threads it owns have ended.

Driven with a real errand runner on a real window. Either the errand is held
open on an event, the way a logo fetch was still in its thread when a test
ended; else its answer starts the next errand, the way the logo queue fetches
one station after another.
"""

from __future__ import annotations

import threading

import pytest
from PySide6.QtWidgets import QApplication, QWidget
from window_teardown import ThreadStillRunning, destroy_windows

from stellody.ui.errand_worker import ErrandRunner

# Long enough that the teardown is certainly waiting when the errand lets go.
RELEASE_AFTER_S = 0.3
# Short, so the thread that never ends is given up on quickly.
GIVE_UP_MS = 200
# Errands in a chain, each started by the answer to the one before.
CHAIN = 3


def _held_errand(application: QApplication):
    """A window whose runner is in an errand that waits for the gate."""
    window = QWidget()
    window.show()
    gate = threading.Event()
    runner = ErrandRunner(window)
    runner.start(gate.wait, _nothing, _nothing)
    return window, runner, gate


def _nothing(_value: object) -> None:
    """Where an answer no test reads goes."""


def _at_once() -> None:
    """An errand that answers immediately, as a stand-in's logo fetch does."""


def test_a_running_errand_is_waited_out_before_its_window_goes(
    application: QApplication,
) -> None:
    window, _, gate = _held_errand(application)
    threading.Timer(RELEASE_AFTER_S, gate.set).start()
    destroy_windows(application)
    # Reaching here at all is the point: before the wait, destroying the
    # window with its thread running ended the process with 0xC0000409.
    assert gate.is_set()
    assert window not in application.topLevelWidgets()


def test_an_answer_that_starts_the_next_errand_is_waited_out_too(
    application: QApplication,
) -> None:
    window = QWidget()
    window.show()
    runner = ErrandRunner(window)
    started: list[int] = []

    def next_errand(_answer: object) -> None:
        # Like the logo queue: each answer delivered starts the next fetch.
        if len(started) < CHAIN:
            started.append(len(started))
            runner.start(_at_once, next_errand, _nothing)

    started.append(0)
    runner.start(_at_once, next_errand, _nothing)
    # The first thread ends with its answer posted but not yet delivered,
    # which is how the teardown found the logo fetch.
    runner.wait()
    destroy_windows(application)
    assert len(started) == CHAIN


def test_a_thread_that_never_ends_is_named_rather_than_aborting(
    application: QApplication,
) -> None:
    _, runner, gate = _held_errand(application)
    try:
        with pytest.raises(ThreadStillRunning, match="ErrandRunner"):
            destroy_windows(application, deadline_ms=GIVE_UP_MS)
    finally:
        gate.set()
        runner.wait()
    destroy_windows(application)
