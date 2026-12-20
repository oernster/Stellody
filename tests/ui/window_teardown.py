"""Destroying a test's windows without destroying a running thread with them.

Every runner the window owns (an errand, a cover, a measurement, a discovery
run) keeps its QThread as a child, so destroying the window destroys the
thread too. Qt ends the process over a QThread destroyed while it still runs:
caught in the suite as a worker dying with 0xC0000409, the fast fail behind
`qFatal`, under `QThread::~QThread` inside `QWidget::~QWidget`. The radio's
logo fetch, started by the last click of a test, was still in its thread when
the teardown deleted the window, in about 3 full runs in 10; holding that
fetch open made it every time (2026-12-20).

The application never meets this: a quit leaves the process before anything
is torn down (`stellody/infrastructure/unwinding.py`). So it is the tests that
wait, here, for every thread a window owns before letting the window go. A
thread that will not end is named as a failure rather than left to abort the
whole worker and every test still queued on it.

**Waiting once is not enough.** A thread waited out may already have posted its
answer; delivering that answer can start the next errand. The logo queue does
exactly that, one station after another. Caught with a fatal message hook: the
events processed between the wait and the delete delivered the first answer,
`_next_logo` started another fetch, then the delete destroyed that one
running. So the threads are waited out and the answers delivered in
rounds until a round leaves nothing running; then only the deletes are sent,
so no answer can be delivered between the last look and the destruction.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QThread
from PySide6.QtWidgets import QApplication, QWidget

# Generous against a stand-in's errand, which answers at once; a thread still
# going after this is stuck, not slow.
THREAD_END_MS = 5_000
# Each round lets one answer start at most one more errand per runner; a test's
# chain of logos is a handful, so still starting after this many is a loop.
SETTLE_ROUNDS = 50


class ThreadStillRunning(AssertionError):
    """A window's thread did not end, so the window cannot safely go."""


def threads_waited_out(widget: QWidget, deadline_ms: int = THREAD_END_MS) -> None:
    """Stop every thread this widget owns and wait until each has ended."""
    for thread in widget.findChildren(QThread):
        thread.quit()
        if not thread.wait(deadline_ms):
            raise ThreadStillRunning(
                f"{thread.parent().__class__.__name__}'s thread was still "
                f"running {deadline_ms} ms after its window was done with"
            )


def _still_running(application: QApplication) -> bool:
    """True while any thread owned by a top level widget is running."""
    return any(
        thread.isRunning()
        for widget in application.topLevelWidgets()
        for thread in widget.findChildren(QThread)
    )


def destroy_windows(
    application: QApplication, deadline_ms: int = THREAD_END_MS
) -> None:
    """Close and destroy every top level widget, its threads waited out first.

    The list is asked for afresh each time: delivering events can itself
    destroy a window, such as a dialog that deletes itself on close.
    """
    for widget in list(application.topLevelWidgets()):
        widget.close()
    for _round in range(SETTLE_ROUNDS):
        for widget in list(application.topLevelWidgets()):
            threads_waited_out(widget, deadline_ms)
        application.processEvents()
        if not _still_running(application):
            break
    else:
        raise ThreadStillRunning(
            f"threads were still being started after {SETTLE_ROUNDS} rounds"
        )
    for widget in list(application.topLevelWidgets()):
        widget.deleteLater()
    application.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    application.processEvents()
