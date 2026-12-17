"""Holding a thread and its worker until that thread has finished.

A runner that lets go of a thread without waiting for it still has to keep two
things alive: the thread, since Qt ends the process over a running thread that
is destroyed; and the worker on it, since that worker lives on the thread
rather than on the interface's.

**The worker is held, not only the thread.** Caught with ProcDump in the full
gate: a shape runner kept the threads it let go of and dropped their workers.
A measuring thread, just started, then handed its `started` signal to a worker
the interface thread had already freed; it faulted as PySide looked for the
worker's Python object. Measured over 300 rounds, letting go of a measurement
freed its worker before its thread had begun it every time; the fault needs
that free to land inside the delivery, which is rare. Held here until the
thread ends, the worker cannot be freed while anything could still reach it.

**Heard on the interface thread.** The end of a held thread is heard through
its `finished` signal, connected to a closure. Measured with the thread still
running when it was handed over, 20 times of 20: the closure ran on the
interface thread, since a QThread object belongs to the thread that made it
rather than to the one it runs. So the list here is only ever touched there.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, QThread


def waited_out(thread: QThread | None) -> None:
    """Ask a thread whose work has ended to stop, then wait until it has.

    For a runner releasing the thread of work that ran to its own end. The
    caller drops its worker only after this returns: by then the thread has
    finished, so nothing can still reach the worker.
    """
    if thread is not None:
        thread.quit()
        thread.wait()
        thread.deleteLater()


class ThreadKeeper(QObject):
    """Holds threads that outlived the errands that started them.

    Given to a runner by something long lived where the runner itself may not
    outlive its errands, such as the window over a dialog that can close mid
    search. Each is let go of the moment it finishes, so nothing is held a
    second longer than the work it is still doing.
    """

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._held: list[tuple[QThread, QObject]] = []

    @property
    def waiting(self) -> int:
        """How many threads are still in work nobody is waiting for."""
        return len(self._held)

    def hold(self, thread: QThread, worker: QObject) -> None:
        """Take a thread over, with the worker it carries.

        The worker is held too. It sits on that thread with no parent of its
        own, so dropping the last reference to it would delete an object its
        thread may still be about to start (if not already running it).

        Connected before the finished state is read, then read: a thread that
        ends between the two would otherwise be held for ever, since its one
        announcement had already been made when the connection was set up.
        """
        thread.setParent(self)
        self._held.append((thread, worker))
        thread.finished.connect(lambda: self._forget(thread))
        if thread.isFinished():
            self._forget(thread)

    def stop(self, milliseconds: int) -> None:
        """Ask everything held to end, then let go of whatever did in time."""
        for thread, _worker in list(self._held):
            thread.quit()
            if thread.wait(milliseconds):
                self._forget(thread)

    def _forget(self, thread: QThread) -> None:
        """Drop one thread that has finished, plus the worker it carried.

        Asked twice for the same thread where it ended as it was handed over,
        so it removes what is there rather than assuming anything is.
        """
        held = [pair for pair in self._held if pair[0] is not thread]
        if len(held) == len(self._held):
            return
        self._held = held
        thread.deleteLater()
