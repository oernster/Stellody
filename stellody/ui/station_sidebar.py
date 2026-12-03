"""Favourites above, recently played beneath, at Radio mode's left (section 16).

Safari's sidebar is the model (Oliver's ruling, item 18): each station its
logo and its name; favourites reordered by dragging, renamed and removed from
a right-click menu. Always shown in Radio mode (item 27), so it has no button.

The lists hold no state of their own. The window reads the favourites and the
recent plays from the library and hands them here whole after every change;
a drop or a rename is only reported, never applied in place, so what is shown
is always what the library holds.
"""

from __future__ import annotations

import math
from collections.abc import Callable

from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import (
    QDragEnterEvent,
    QDragMoveEvent,
    QDropEvent,
    QIcon,
    QStandardItem,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QLabel,
    QLineEdit,
    QListView,
    QVBoxLayout,
    QWidget,
)

from stellody.domain.radio import Station
from stellody.ui.station_model import (
    STATION_MIME,
    Named,
    StationModel,
    StationPictures,
    dragged_uuids,
    station_of,
)
from stellody.ui.theme import ROW_HEIGHT_PX

FAVOURITES_HEADING = "Favourites"
RECENT_HEADING = "Recently played"
# Wide enough for a logo and a station name of ordinary length, as Safari's
# sidebar is at its usual width.
SIDEBAR_PX = 240
# A logo stands as tall as a line of the library's tree.
SIDEBAR_LOGO_PX = ROW_HEIGHT_PX
COPY = Qt.DropAction.CopyAction


def sidebar_line(name: str) -> QStandardItem:
    """One line: a logo and a name, never edited unless the list allows it."""
    line = QStandardItem(name)
    line.setEditable(False)
    return line


def favourite_line(name: str) -> QStandardItem:
    """A favourite's line, whose name Rename edits in place (FR-R62)."""
    line = QStandardItem(name)
    line.setEditable(True)
    return line


class StationList(QListView):
    """One section's stations, each a small logo and its name."""

    def __init__(
        self,
        pictures: StationPictures,
        item: Callable[[str], QStandardItem] = sidebar_line,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        # Named so the sheet can ring the station in hand (RADIO.md item 38).
        self.setObjectName("StationList")
        self._pictures = pictures
        self.lines = StationModel(self._picture, item, self, tip=pictures.tip)
        self.setModel(self.lines)
        self.setIconSize(QSize(SIDEBAR_LOGO_PX, SIDEBAR_LOGO_PX))
        self.setUniformItemSizes(True)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

    def show_named(self, named: tuple[Named, ...]) -> None:
        """Show exactly these stations under these names."""
        self.lines.show(named)

    def current_station(self) -> Station | None:
        """The highlighted station; None when nothing is highlighted."""
        return station_of(self.currentIndex())

    def _picture(self, station: Station) -> QIcon:
        """The station's logo at a line's height, in device pixels."""
        edge = math.ceil(SIDEBAR_LOGO_PX * self.devicePixelRatioF())
        return self._pictures.icon(station, edge)


class FavouriteList(StationList):
    """The favourites: a station dropped here is kept where it lands."""

    # A station's identity and the row it was dropped before (FR-R61).
    dropped = Signal(str, int)
    # A favourite's identity and the name typed for it (FR-R62).
    renamed = Signal(str, str)

    def __init__(
        self, pictures: StationPictures, parent: QWidget | None = None
    ) -> None:
        super().__init__(pictures, favourite_line, parent)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(COPY)
        self.setDropIndicatorShown(True)
        self.itemDelegate().commitData.connect(self._committed)

    def rename(self, uuid: str) -> None:
        """Open the favourite `uuid`'s name for editing."""
        row = self.lines.row_of(uuid)
        if row is not None:
            where = self.lines.index(row, 0)
            self.setCurrentIndex(where)
            self.edit(where)

    def drop_row(self, point: QPoint) -> int:
        """The row a drop at `point` goes before: below the middle, the next."""
        where = self.indexAt(point)
        if not where.isValid():
            return self.lines.rowCount()
        below = point.y() > self.visualRect(where).center().y()
        return where.row() + int(below)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        """Take a station; refuse anything else."""
        self._take(event, super().dragEnterEvent)

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        """Take a station wherever it is over the list."""
        self._take(event, super().dragMoveEvent)

    def dropEvent(self, event: QDropEvent) -> None:
        """Report the station dropped and where; the window keeps it there."""
        uuids = dragged_uuids(event.mimeData())
        if not uuids:
            event.ignore()
            return
        event.setDropAction(COPY)
        event.accept()
        self.setState(QAbstractItemView.State.NoState)
        self.dropped.emit(uuids[0], self.drop_row(event.position().toPoint()))

    def _take(self, event: QDragMoveEvent, inherited) -> None:
        """Let Qt draw where it would land, then accept a station as a copy."""
        if not event.mimeData().hasFormat(STATION_MIME):
            event.ignore()
            return
        inherited(event)
        event.setDropAction(COPY)
        event.accept()

    def _committed(self, editor: QWidget) -> None:
        """Report the name typed for the favourite being edited."""
        station = self.current_station()
        if station is not None and isinstance(editor, QLineEdit):
            self.renamed.emit(station.uuid, editor.text())


class StationSidebar(QWidget):
    """The two sections, one above the other, at a fixed width."""

    def __init__(
        self, pictures: StationPictures, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName("StationSidebar")
        self.setFixedWidth(SIDEBAR_PX)
        self.favourites = FavouriteList(pictures, self)
        self.recent = StationList(pictures, parent=self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        for heading, listing in (
            (FAVOURITES_HEADING, self.favourites),
            (RECENT_HEADING, self.recent),
        ):
            layout.addWidget(QLabel(heading, self))
            layout.addWidget(listing)

    def lists(self) -> tuple[StationList, ...]:
        """Both sections, in reading order."""
        return (self.favourites, self.recent)

    def show_stations(
        self, favourites: tuple[Named, ...], recent: tuple[Station, ...]
    ) -> None:
        """Show the favourites under their names and the recent plays."""
        self.favourites.show_named(favourites)
        self.recent.show_named(tuple((station, station.name) for station in recent))

    def stations(self) -> tuple[Station, ...]:
        """Every station either section shows."""
        return self.favourites.lines.stations() + self.recent.lines.stations()

    def redraw(self, uuid: str | None = None) -> None:
        """Picture the station `uuid` again in both; every station when None."""
        for listing in self.lists():
            listing.lines.redraw(uuid)
