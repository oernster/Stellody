"""The real window the menu ring tests drive, plus the keys they press.

Shared by the walk along the titles and the tests of a menu while it is
down, so both build the same window and press keys the same way.
"""

from __future__ import annotations

import contextlib
import pathlib
import tempfile

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu
from steady_devices import steady_devices

from stellody.composition import build_window
from stellody.infrastructure.store import SqliteLibraryStore
from stellody.ui.settings_keys import SETTING_ROOT

TITLES = ("&File", "&Edit", "&View", "&Sound", "&Control", "&Help")


@contextlib.contextmanager
def a_window(application: QApplication):
    """The real window over a throwaway store, pointed at a folder."""
    folder = pathlib.Path(tempfile.mkdtemp())
    store = SqliteLibraryStore(str(folder / "t.sqlite3"))
    store.set_setting(SETTING_ROOT, str(folder))
    made = build_window(store, devices=steady_devices())
    made.show()
    application.processEvents()
    try:
        yield made
    finally:
        made.close()
        store.close()


def press(application: QApplication, key: Qt.Key) -> None:
    """One key, at whatever currently holds focus."""
    QTest.keyClick(application.focusWidget(), key)


def opened(window) -> list[str]:
    """Every menu popup showing."""
    return [menu.title() for menu in window.findChildren(QMenu) if menu.isVisible()]


def live(window) -> QMenu | None:
    """Whichever menu is down, if one is."""
    showing = [menu for menu in window.findChildren(QMenu) if menu.isVisible()]
    return showing[0] if showing else None
