"""A fetcher asked from the main thread leaves nothing to run at exit.

A worker thread's manager is let go of when that thread ends, heard through
the thread's `finished` signal. The main thread's `finished` is only emitted
as the process shuts down, after the interpreter has gone; measured with
ProcDump attached: the hook connected there ran into a finalised interpreter
and faulted reading address 0xe8, every time this suite's request tests ran
alone, while the exit code still read 0. So nothing is connected there: the
main thread's manager lives as long as the fetcher does.
"""

from __future__ import annotations

from PySide6.QtCore import SIGNAL, QThread
from PySide6.QtWidgets import QApplication

from tests.infrastructure.fetching_support import Service, fetching

FINISHED = SIGNAL("finished()")


def test_asking_from_the_main_thread_hooks_nothing_to_its_end(
    application: QApplication,
) -> None:
    """The main thread ends only after Python has; nothing may wait for it."""
    main = QThread.currentThread()
    before = main.receivers(FINISHED)
    service = Service(body={"ok": True})
    try:
        assert fetching().json(service.address, {}) == {"ok": True}
    finally:
        service.close()
    assert main.receivers(FINISHED) == before
