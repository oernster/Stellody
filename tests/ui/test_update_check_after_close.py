"""A closed window asks nothing more about updates.

The window's update check waits a few seconds after the window is built
before asking. A window closed inside that wait, its library closed with it,
used to ask all the same: the check then read the skipped version from a
closed database, raising inside whatever was running at the time.
"""

from __future__ import annotations

import pathlib
import tempfile

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from steady_devices import steady_devices

from stellody.composition import build_window
from stellody.infrastructure.store import SqliteLibraryStore
from stellody.ui.settings_keys import SETTING_ROOT
from stellody.ui.update_check import LAUNCH_DELAY_MS

# Waited past the launch delay by this much, so the check would have fired.
MARGIN_MS = 500


def test_a_closed_window_asks_nothing(application: QApplication, qtbot) -> None:
    """Closing the window and its library leaves no check waiting to run."""
    folder = pathlib.Path(tempfile.mkdtemp())
    store = SqliteLibraryStore(str(folder / "t.sqlite3"))
    store.set_setting(SETTING_ROOT, str(folder))
    window = build_window(store, devices=steady_devices())
    window.show()
    application.processEvents()
    window.close()
    store.close()
    waited = []
    QTimer.singleShot(LAUNCH_DELAY_MS + MARGIN_MS, lambda: waited.append(True))
    qtbot.waitUntil(lambda: bool(waited), timeout=LAUNCH_DELAY_MS * 2)
