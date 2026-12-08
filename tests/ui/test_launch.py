"""Launch does nothing to the music folder; quitting mid-scan lets go.

Both were felt rather than seen: opening the application walked a large library
every time; quitting during that walk left the window frozen while Qt
waited for a scan it had no way to interrupt.

Qt is never mocked. The store and the walker are hand-written fakes, so what is
asserted is what the window asked them for.
"""

from __future__ import annotations

import time

from machine_names import own
from PySide6.QtWidgets import QApplication
from recording_player import RecordingPlayer

from stellody import launch
from stellody.application.loading import LoadLibrary
from stellody.application.scan import ScanLibrary
from stellody.application.transport import Transport
from stellody.application.values import FolderListing, FolderRecord, SourceRecord
from stellody.domain.overrides import AlbumEdit, Override
from stellody.infrastructure import unwinding
from stellody.infrastructure.instance import SingleInstance
from stellody.ui.main_window import MainWindow
from stellody.ui.scan_summary import ScanSummaryDialog
from stellody.ui.settings_keys import FALSE, SETTING_ROOT, SETTING_SCAN_FINISHED, TRUE
from stellody.ui.worker import ScanRunner

ROOT = "H:/FLACMusic"
# Names of this test's own, so a real copy of the application running
# on this machine is neither consulted nor disturbed; each test process's own,
# so parallel workers do not claim each other's (`machine_names.py`).
TEST_GUARD = own("Stellody.launch.tests.guard")
TEST_CLAIM = own("Stellody.launch.tests.claim")
TEST_CHANNEL = own("Stellody.launch.tests.activation")
# More folders than a cancelled scan will get through; more than the test is
# willing to wait for one that ignores the ask.
FOLDERS_IN_A_LONG_SCAN = 200_000
PATIENCE_S = 5.0
FOLDER = f"{ROOT}/Sasha/Involver"


class SpyWalker:
    """A walker that refuses to be used, remembering every ask."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def walk(self, root: str):
        """Record the ask. Launch must never reach here."""
        self.calls.append(f"walk {root}")
        return iter(())

    def count(self, root: str) -> int:
        """Record the ask. Launch must never reach here either."""
        self.calls.append(f"count {root}")
        return 0

    def reachable(self, root: str) -> bool:
        """Record the ask. Launch must never reach here either."""
        self.calls.append(f"reachable {root}")
        return True


class FakeStore:
    """A store holding one remembered folder, plus the settings."""

    def __init__(self, records: tuple[FolderRecord, ...], settings: dict) -> None:
        self.records = records
        self.settings = dict(settings)

    def all_overrides(self) -> tuple[Override, ...]:
        """Nothing accepted; these stores stand in for an untouched library."""
        return ()

    def all_album_edits(self) -> tuple[AlbumEdit, ...]:
        """Nothing stated either, for the same reason."""
        return ()

    def load_folders(self) -> tuple[FolderRecord, ...]:
        """What the last scan wrote down."""
        return self.records

    def file_signatures(self) -> dict[str, tuple[int, int]]:
        """Nothing on record, so every folder would be read afresh."""
        return {}

    def save_folder(self, record: FolderRecord) -> None:
        """A scan that reaches here in these tests has already gone wrong."""
        raise AssertionError("no folder should be read")

    def mark_absent(self, seen_paths: frozenset[str]) -> int:
        """Nothing goes missing in these tests."""
        return 0

    def get_setting(self, key: str, default: str = "") -> str:
        """One stored setting."""
        return self.settings.get(key, default)

    def set_setting(self, key: str, value: str) -> None:
        """Store one setting."""
        self.settings[key] = value

    def close(self) -> None:
        """Nothing to release."""


def remembered() -> tuple[FolderRecord, ...]:
    """One folder of two tracks, as a completed scan would have left it."""
    sources = tuple(
        SourceRecord(
            path=f"{FOLDER}/0{number}.flac",
            file_name=f"0{number}.flac",
            duration_ms=1000,
            sample_rate=44100,
            bit_depth=16,
            album="Involver",
            album_artist="Sasha",
            title=f"Track {number}",
            track=number,
        )
        for number in (1, 2)
    )
    return (FolderRecord(folder=FOLDER, sources=sources),)


def window(
    application: QApplication, store: FakeStore, walker: SpyWalker
) -> MainWindow:
    """A window over fakes, with nothing behind the walker but a spy."""

    def session():
        return ScanLibrary(walker, None, None, store), store

    return MainWindow(
        scan_session=session,
        loader=LoadLibrary(store),
        transport=Transport(RecordingPlayer()),
        settings=store,
    )


def test_launch_reads_the_store_and_never_the_music_folder(
    application: QApplication,
) -> None:
    walker = SpyWalker()
    store = FakeStore(remembered(), {SETTING_ROOT: ROOT, SETTING_SCAN_FINISHED: TRUE})
    made = window(application, store, walker)
    made.load_remembered()
    assert walker.calls == []
    assert made._model.rowCount() == 1
    assert "1 albums" in made.statusBar().currentMessage()
    made.close()


def test_a_scan_that_never_finished_says_so_rather_than_looking_short(
    application: QApplication,
) -> None:
    walker = SpyWalker()
    store = FakeStore(remembered(), {SETTING_ROOT: ROOT, SETTING_SCAN_FINISHED: FALSE})
    made = window(application, store, walker)
    made.load_remembered()
    assert "did not finish" in made.statusBar().currentMessage()
    assert walker.calls == []
    made.close()


def test_a_library_scanned_before_the_marker_existed_reads_as_finished(
    application: QApplication,
) -> None:
    """An absent setting means an older version wrote it, not an interruption."""
    walker = SpyWalker()
    store = FakeStore(remembered(), {SETTING_ROOT: ROOT})
    made = window(application, store, walker)
    made.load_remembered()
    assert "did not finish" not in made.statusBar().currentMessage()
    made.close()


def test_with_no_folder_chosen_it_asks_for_one_rather_than_scanning(
    application: QApplication,
) -> None:
    walker = SpyWalker()
    store = FakeStore((), {})
    made = window(application, store, walker)
    made.load_remembered()
    assert made.statusBar().currentMessage() == "Choose a music folder to begin."
    assert walker.calls == []
    made.close()


def test_starting_a_scan_records_that_one_is_unfinished(
    application: QApplication, monkeypatch
) -> None:
    """The marker is written before the walk, so a kill cannot outrun it."""
    walker = SpyWalker()
    store = FakeStore(remembered(), {SETTING_ROOT: ROOT, SETTING_SCAN_FINISHED: TRUE})
    made = window(application, store, walker)
    # A finished scan reports what it found in a modal dialog, whose event loop
    # would never be left in a test with nobody to close it.
    monkeypatch.setattr(ScanSummaryDialog, "exec", lambda self: None)
    made.start_scan()
    assert store.settings[SETTING_SCAN_FINISHED] == FALSE
    made._runner.wait()
    made.close()


class SlowWalker:
    """A walker with more folders than a test would wait for."""

    def __init__(self, folders: int) -> None:
        self.folders = folders
        self.yielded = 0

    def count(self, root: str) -> int:
        """How many are coming."""
        return self.folders

    def reachable(self, root: str) -> bool:
        """The root is there."""
        return True

    def walk(self, root: str):
        """Yield empty folders, counting how many were asked for."""
        for number in range(self.folders):
            self.yielded += 1
            yield FolderListing(folder=f"{root}/{number}", audio=())


def test_quitting_during_a_scan_stops_it_rather_than_waiting_it_out(
    application: QApplication,
) -> None:
    """Qt cannot interrupt a running slot, so wait() has to cancel first."""
    walker = SlowWalker(FOLDERS_IN_A_LONG_SCAN)
    store = FakeStore(remembered(), {SETTING_ROOT: ROOT})
    scanner = ScanLibrary(walker, None, None, store)
    runner = ScanRunner()
    started = time.monotonic()
    assert runner.start(lambda: (scanner, store), ROOT) is True
    runner.wait()
    assert time.monotonic() - started < PATIENCE_S
    assert walker.yielded < FOLDERS_IN_A_LONG_SCAN


def test_a_second_launch_brings_the_hidden_window_back(
    application: QApplication, tmp_path
) -> None:
    """Closed to the tray, the window is hidden and has no taskbar button.

    So opening Stellody again starts another copy, which is almost never what
    was meant by it. That copy reaches this one over the channel instead.
    """
    store = FakeStore(remembered(), {SETTING_ROOT: ROOT})
    made = window(application, store, SpyWalker())
    made.show()
    application.processEvents()
    made.hide()
    application.processEvents()
    assert made.isVisible() is False, "closed to the tray"

    running = SingleInstance(TEST_GUARD, TEST_CLAIM, TEST_CHANNEL)
    later = SingleInstance(TEST_GUARD, TEST_CLAIM, TEST_CHANNEL)
    try:
        assert running.take() is True
        assert running.listen(made.restore_from_tray) is True
        assert later.ask() is True
        application.processEvents()
        assert made.isVisible() is True, "the running copy came forward"
    finally:
        running.release()
        later.release()


class RefusedClaim:
    """A copy launched while another already holds the claim."""

    def __init__(self, *_: object) -> None:
        self.asked = False

    def take(self) -> bool:
        """Somebody else has it."""
        return False

    def ask(self) -> bool:
        """Which is what this copy does about it."""
        self.asked = True
        return True

    def release(self) -> None:
        """Never reached, since this copy never had it."""


def test_a_second_copy_asks_and_leaves_rather_than_opening_a_window(
    application: QApplication, monkeypatch
) -> None:
    """It gets no store, no window and no event loop of its own.

    The interface scale is still asked for first, before the application is
    built: Qt reads it then and never again. Recorded rather than applied, so
    this test leaves the environment of the run as it found it.
    """
    refused = RefusedClaim()
    order: list[str] = []

    def built(_argv: list[str]) -> QApplication:
        order.append("application")
        return application

    monkeypatch.setattr(launch, "QApplication", built)
    monkeypatch.setattr(
        launch, "use_interface_scale", lambda _environment: order.append("scale")
    )
    monkeypatch.setattr(launch.instance, "SingleInstance", lambda: refused)

    def never(*_: object, **__: object) -> None:
        raise AssertionError("a second copy must not open the library")

    monkeypatch.setattr(launch, "open_store", never)
    assert launch._start([]) == launch.ALREADY_RUNNING
    assert refused.asked is True, "it asked the running copy to come forward"
    assert order == ["scale", "application"], "the scale is asked for first"


class _Straggler:
    """A window with a cover lookup still inside its own network read."""

    lookups_in_flight = 1
    radio_errands_in_flight = False


class _RadioStraggler:
    """A window with a station still connecting on its errand's thread."""

    lookups_in_flight = 0
    radio_errands_in_flight = True


class _Settled:
    """A window with nothing outstanding at all."""

    lookups_in_flight = 0
    radio_errands_in_flight = False


class TestHowTheProcessIsLeft:
    """A quit taken during a lookup used to be a crash rather than a quit.

    A request cannot be stopped in the middle: it runs to its own timeout,
    twenty seconds for a search and thirty for a picture. Qt ends the process
    over a running thread that is destroyed, so the ordinary unwinding turns a
    quit into an abort. Measured on 2026-09-05, from Qt6Core.
    """

    def test_a_settled_window_leaves_the_ordinary_way(self, monkeypatch) -> None:
        def never(_code: int) -> None:
            raise AssertionError("nothing was outstanding")

        monkeypatch.setattr(unwinding, "leave_at_once", never)
        assert unwinding.left_with(0, _Settled()) == 0

    def test_a_lookup_still_reading_leaves_without_unwinding(self, monkeypatch) -> None:
        left: list[int] = []
        monkeypatch.setattr(unwinding, "leave_at_once", left.append)
        unwinding.left_with(3, _Straggler())
        assert left == [3], "it left with the code it meant"

    def test_a_radio_errand_still_running_leaves_without_unwinding(
        self, monkeypatch
    ) -> None:
        """Measured on 2026-12-02: exit code 127 where nought was meant."""
        left: list[int] = []
        monkeypatch.setattr(unwinding, "leave_at_once", left.append)
        unwinding.left_with(3, _RadioStraggler())
        assert left == [3], "it left with the code it meant"
