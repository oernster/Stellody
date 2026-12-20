"""One connection pool per asking thread: made, held and let go of in turn.

Each thread that asks gets a pool of its own, kept until that thread ends. Qt
objects belong to the thread that made them, while a discovery runs on a thread
of its own, so a pool has to live where the requests are made rather than where
the fetcher was.

**One pool per thread rather than one for whichever asked last.** A stopped run
is abandoned rather than waited for, so the next run can be asking through the
same fetcher before the old thread has ended. Measured on 2026-09-14 against
loopback services with one manager held: the new run asking replaced the old
run's manager and deleted its reply under it, so the old thread never ended.
The old thread ending let go of the new run's manager mid-request, which lost
that request or took the process down with an access violation.

**A finished thread's pool is deleted by that thread, never by Python.**
Closing it from the interface thread deadlocked: measured on 2026-12-20, 5
runs in 600 under load hung for good. `clearConnectionCache` is called with
the GIL held and waits for the manager's own HTTP thread to stop, while that
thread needs the GIL to deliver its events. The pool's `deleteLater` is
connected instead, C++ to C++, to the thread's `finished`, which Qt emits from
the ending thread and follows with that thread's deferred deletes; the wait
then happens on a thread holding nothing.

**Nothing here opens a connection.** The pool is made by whatever the fetcher
hands in, so this module needs no networking package and the offline test's
list of modules that can reach a socket stays as short as it was.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from PySide6.QtCore import SIGNAL, SLOT, QCoreApplication, QObject, Qt, QThread


class Pool(Protocol):
    """Pooled connections that can be closed: Qt's access manager."""

    def clearConnectionCache(self) -> None:
        """Close every connection held for reuse."""

    def deleteLater(self) -> None:
        """Be destroyed, connections and all, by the thread it lives on."""


# Makes a pool owned by the object given; None leaves its life to Python.
Make = Callable[[QObject | None], Pool]


@dataclass
class Held:
    """One asking thread's pool, with when it last asked.

    The stamp lives with the pool because the connections it judges are that
    pool's own: a pool just built holds none to have gone stale.
    """

    pool: Pool
    # When the last request went out, so the next can tell whether the
    # connection it would reuse has been sitting there too long. None until
    # one has, since there is nothing to reuse before that.
    last_ask: float | None = None


class PerThread:
    """The pools of every thread that asks, each let go of in its turn."""

    def __init__(
        self,
        make: Make,
        clock: Callable[[], float],
        idle_limit_s: float,
        pool: Pool | None = None,
    ) -> None:
        self._make = make
        self._clock = clock
        self._idle_limit_s = idle_limit_s
        # Reached from every thread that asks and from the loop that hears one
        # of them end, so it is only ever touched under the lock.
        self._held: dict[QThread, Held] = {}
        self._holding = threading.Lock()
        if pool is not None:
            self._held[QThread.currentThread()] = Held(pool)

    def here(self) -> Held:
        """What belongs to the thread doing the asking; made where it is missing.

        A pool just built holds no connection, so it starts with no stamp: one
        carried over from another pool would throw away a cache that was never
        filled.
        """
        here = QThread.currentThread()
        with self._holding:
            held = self._held.get(here)
            if held is None:
                held = Held(self._made_for(here))
                self._held[here] = held
        return held

    def ready(self) -> Pool:
        """This thread's pool to ask through now, stamped as asking.

        On a connection still worth believing in: one left standing longer
        than the idle limit is thrown away first, since the host will have let
        go of its end while nothing here was looking.
        """
        held = self.here()
        now = self._clock()
        if held.last_ask is not None and now - held.last_ask > self._idle_limit_s:
            held.pool.clearConnectionCache()
        held.last_ask = now
        return held.pool

    def let_go_if_idle(self) -> None:
        """Close this thread's connections once they have stood past the limit.

        Asked from a run's pause (`resting.py`), on the run's own thread, so
        the host never gets to close them first. Nothing is made here: a
        thread that has not asked has nothing to let go of.
        """
        with self._holding:
            held = self._held.get(QThread.currentThread())
        if held is None or held.last_ask is None:
            return
        if self._clock() - held.last_ask > self._idle_limit_s:
            held.pool.clearConnectionCache()
            held.last_ask = None

    def _made_for(self, here: QThread) -> Pool:
        """A pool for the asking thread, with its end arranged.

        **The main thread's belongs to the application.** That thread ends
        only after the interpreter has, so a hook on its end runs into nothing:
        measured with ProcDump, it faulted at every exit while the exit code
        still read 0. Left to Python instead, a pool dies wherever the
        collector next runs, which can be another thread: measured, that
        aborted the run mid-request. Owned by the application, Qt deletes it
        on the main thread when the application goes and no Python runs then.

        Any other thread's is deleted by that thread as it ends, then
        forgotten here, naming that thread. See `_forget` for why it has to
        be told; the module says why Python never closes it.
        """
        if QThread.isMainThread():
            return self._make(QCoreApplication.instance())
        pool = self._make(None)
        # Strings rather than a bound method, so the connection is Qt's own
        # with no Python in it: the deletion must not need the GIL.
        QObject.connect(
            here,
            SIGNAL("finished()"),
            pool,
            SLOT("deleteLater()"),
            Qt.ConnectionType.DirectConnection,
        )
        # Forgotten only once Qt has destroyed it, on the thread doing so:
        # Python dropping a pool it still owns deletes it a second time.
        pool.destroyed.connect(
            lambda: self._forget(here), Qt.ConnectionType.DirectConnection
        )
        return pool

    def _forget(self, thread: QThread) -> None:
        """Drop an ended thread's pool, which that thread has already deleted.

        Deleting it is what closes its connections. A run keeps them open
        between requests, which is what the gap the terms ask for makes worth
        doing. Nothing closed them when the run finished, so two idle sockets
        were left behind on a thread that had ended; Qt tore them down half a
        minute later with nobody home.

        Measured on 2026-09-08 from the diary, over two runs of different
        lengths: `QIODevice::read (QSslSocket): device not open`, twice, at
        29.914s and 29.877s after the last request, one for each host asked.
        A delay that steady against runs that differ by a second is a fixed
        idle timeout rather than anything about the run.

        **Told which thread ended rather than working it out.** An earlier
        version let go of whatever pool was held at the moment the end was
        heard, which by then could belong to the next run.

        Heard on the ending thread, from the pool's `destroyed`: measured on
        2026-12-20, every one of 300 pools was forgotten before `wait()` on
        its thread returned. Heard any earlier, from `finished`, Python
        dropped a pool Qt was about to delete and the process died of a
        corrupt heap, 8 runs in 600. Nothing is called on the pool here; it
        no longer exists.
        """
        with self._holding:
            self._held.pop(thread, None)
