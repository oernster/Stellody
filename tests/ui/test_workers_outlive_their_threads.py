"""A worker is let go of only once the thread it runs on has finished.

Caught with ProcDump in the full gate: a measuring thread, just started, handed
its `started` signal to a worker the interface thread had already freed, then
faulted reading address 0x8 as PySide looked for the worker's Python object.
Letting go of a measurement dropped the worker at once while its thread had
not yet begun it; measured over 300 rounds, it was freed at the let go every
time. The fault itself needs the free to land inside the delivery, which is
rare; the free is not, so the free is what is asserted.

Each case lets go of a worker straight after starting it, before its thread
has begun the work, then reads a weak reference: alive while its thread can
still run it, gone once that thread has ended. A worker already inside its
run is held by that run, so letting go later proves nothing.
"""

from __future__ import annotations

import threading
import weakref

from PySide6.QtWidgets import QApplication
from results_support import expansion, waited_for
from test_discovery_stopping import Wedged

from stellody.application.artwork import AlbumArtSources
from stellody.domain.track import TrackSource
from stellody.ui.art_worker import ArtRunner
from stellody.ui.discovery_worker import DiscoveryRunner
from stellody.ui.expansion_worker import ExpansionRunner
from stellody.ui.shape_worker import ShapeRunner

# How long a blocked worker waits for its test before giving up on its own,
# so a failing test cannot leave a thread behind for ever.
BLOCK_LIMIT_S = 10
# A wait that returns at once, so whatever it lets go of is let go of before
# the thread has had a chance to begin.
NO_WAIT_MS = 0
SOURCE = TrackSource(path="first.flac")
OTHER = TrackSource(path="second.flac")
COVER = AlbumArtSources(key="aaaa", sidecars=("first.jpg",))
ARTIST = "id-blocked"


class Held:
    """Work that will not end until the test lets it, whatever it is told."""

    def __init__(self) -> None:
        self.released = threading.Event()

    def block(self) -> None:
        """Sit in the work until released, ignoring any request to give up."""
        self.released.wait(BLOCK_LIMIT_S)

    def measured(self, source, cancelled=None, progress=None):
        """A shape measurement that will not end."""
        self.block()

    def reading(self, sources):
        """A cover read that will not end."""
        self.block()

    def albums_of(self, identifier, wanted=None):
        """An artist lookup that will not end."""
        self.block()
        return ()


def _released(application: QApplication, worker: weakref.ref) -> bool:
    """Whether the worker is let go of once its thread can end."""
    return waited_for(application, lambda: worker() is None)


def test_a_measurement_let_go_of_keeps_its_worker(application) -> None:
    """The fault ProcDump caught: a highlight moving on at once."""
    held = Held()
    runner = ShapeRunner(held)
    runner.measure(SOURCE)
    worker = weakref.ref(runner._worker)
    runner.measure(OTHER)
    alive = worker() is not None
    held.released.set()
    runner.stop()
    assert alive, "freed while its thread could still begin it"
    assert _released(application, worker), "and let go of once that thread ended"


def test_a_cover_read_waited_out_keeps_its_worker(application) -> None:
    held = Held()
    runner = ArtRunner(held)
    runner.want(COVER)
    worker = weakref.ref(runner._worker)
    runner.wait(NO_WAIT_MS)
    alive = worker() is not None
    held.released.set()
    runner.stop()
    assert alive, "freed while its thread could still begin it"
    assert _released(application, worker), "and let go of once that thread ended"


def test_a_stopped_run_keeps_its_worker(application) -> None:
    wedged = Wedged()
    runner = DiscoveryRunner()
    assert runner.start(wedged, (), ("Blues",))
    worker = weakref.ref(runner._worker)
    runner.cancel()
    alive = worker() is not None
    wedged.let_go.set()
    runner.wait()
    assert alive, "freed while its thread could still begin it"
    assert _released(application, worker), "and let go of once that thread ended"


def test_a_question_given_up_on_keeps_its_worker(application) -> None:
    held = Held()
    runner = ExpansionRunner(expansion(held))
    assert runner.ask(ARTIST)
    worker = weakref.ref(runner._asking[ARTIST][1])
    runner.stop(NO_WAIT_MS)
    alive = worker() is not None
    held.released.set()
    assert alive, "freed while its thread could still begin it"
    assert _released(application, worker), "and let go of once that thread ended"
