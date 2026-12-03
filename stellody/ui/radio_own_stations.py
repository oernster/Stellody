"""The listener's own stations and favourites as M3U (RADIO.md FR-R33, FR-R35).

Offered from the favourites' right-click menu and from the File menu, in Radio
mode only (Oliver's ruling, item 44). A station added by address joins the
favourites, since they are the only place a station of the listener's own can
be reached; letting it go from there forgets it (`radio_favourites.py`).

An import matches each entry to a known station by address first and keeps any
other as the listener's own; an export writes the favourites under the names
they are shown by, through the library's writer, so nothing here writes to
disk itself (`tests/structural/test_readonly.py`). Everything here reads or
writes the library on the interface thread, as the favourites do; only the
file is the listener's to choose, through the two pickers below (stood in front
of by the tests).
"""

from __future__ import annotations

import pathlib
from collections.abc import Callable

from PySide6.QtCore import Slot
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QFileDialog, QMenu, QWidget

from stellody.shared.version import APP_NAME
from stellody.ui.menus import menu_action
from stellody.ui.settings_keys import UNPLAYABLE_MESSAGE_MS
from stellody.ui.station_form import StationForm

ADD_STATION = "Add a station by address..."
IMPORT_FAVOURITES = "Import favourites..."
EXPORT_FAVOURITES = "Export favourites..."
ADD_STATION_MENU = "Add a &station by address..."
IMPORT_MENU = "&Import favourites..."
EXPORT_MENU = "E&xport favourites..."
M3U_FILTER = "M3U playlists (*.m3u *.m3u8);;All files (*)"
EXPORT_NAME = f"{APP_NAME} favourites.m3u"
ADDED = "Added {name} to your favourites"
EXPORTED = "Exported {count} favourites to {file}"
IMPORTED = "Added {count} favourites from {file}"
NOT_WRITTEN = "Could not write {file}: {reason}"
NOT_READ = "Could not read {file}: {reason}"
M3U_ENCODING = "utf-8"

# A line of a station menu: its words and what it does (`radio_favourites.py`).
MenuLine = tuple[str, Callable[[], None]]


def save_path(parent: QWidget) -> str:
    """Where to write the favourites; empty when the listener cancels."""
    path, _kind = QFileDialog.getSaveFileName(
        parent, EXPORT_FAVOURITES, EXPORT_NAME, M3U_FILTER
    )
    return path


def open_path(parent: QWidget) -> str:
    """Which M3U to read; empty when the listener cancels."""
    path, _kind = QFileDialog.getOpenFileName(parent, IMPORT_FAVOURITES, "", M3U_FILTER)
    return path


class RadioOwnStations:
    """Adding a station by address; favourites out to and in from M3U."""

    def _add_own_station_actions(self, file_menu: QMenu) -> None:
        """The three File menu entries, shown in Radio mode only."""
        file_menu.addSeparator()
        self._own_actions: tuple[QAction, ...] = (
            menu_action(file_menu, self, ADD_STATION_MENU, self.add_own_station),
            menu_action(file_menu, self, IMPORT_MENU, self.import_favourites),
            menu_action(file_menu, self, EXPORT_MENU, self.export_favourites),
        )
        for action in self._own_actions:
            action.setVisible(False)

    def own_station_lines(self) -> tuple[MenuLine, ...]:
        """The same three, for the favourites' right-click menu."""
        return (
            (ADD_STATION, self.add_own_station),
            (IMPORT_FAVOURITES, self.import_favourites),
            (EXPORT_FAVOURITES, self.export_favourites),
        )

    @Slot()
    def add_own_station(self) -> None:
        """Open the form; keep the station it names once it is accepted."""
        if self._radio is None:
            return
        form = StationForm(self.theme_mode, self)
        form.accepted.connect(lambda: self.keep_own_station(*form.chosen()))
        self._station_form = form
        form.open()

    def keep_own_station(self, name: str, url: str) -> None:
        """Keep a station of the listener's own among the favourites."""
        library = self._radio.library
        station = library.add_custom(name, url)
        library.add_favourite(station)
        self.show_sidebar()
        self._say(ADDED.format(name=station.name))

    @Slot()
    def export_favourites(self) -> None:
        """Write the favourites to an M3U the listener chooses."""
        if self._radio is None:
            return
        chosen = save_path(self)
        if not chosen:
            return
        path = pathlib.Path(chosen)
        try:
            count = self._radio.library.export_m3u_to(chosen)
        except OSError as error:
            self._say(NOT_WRITTEN.format(file=path.name, reason=error.strerror))
            return
        self._say(EXPORTED.format(count=count, file=path.name))

    @Slot()
    def import_favourites(self) -> None:
        """Add the stations of an M3U the listener chooses to the favourites."""
        if self._radio is None:
            return
        chosen = open_path(self)
        if not chosen:
            return
        path = pathlib.Path(chosen)
        try:
            text = path.read_text(encoding=M3U_ENCODING, errors="replace")
        except OSError as error:
            self._say(NOT_READ.format(file=path.name, reason=error.strerror))
            return
        count = self._radio.library.import_m3u(text)
        self.show_sidebar()
        self._say(IMPORTED.format(count=count, file=path.name))

    def _say(self, words: str) -> None:
        """One line on the status bar, held as long as a refusal is."""
        self.statusBar().showMessage(words, UNPLAYABLE_MESSAGE_MS)
