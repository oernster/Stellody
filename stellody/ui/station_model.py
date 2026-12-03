"""Stations as items, for every view of them (RADIO.md sections 15 and 16).

The grid of a country's stations and both lists of the sidebar show stations
the same way: each item carries its station, a drag carries the stations'
identities, a picture is the logo when held and the initials until then. That
is written once here rather than kept alike in three places.

**One store of logos for the window** (FR-R65). A logo fetched for a tile in
the grid draws beside the same station in the sidebar too, since both ask the
one `StationPictures` the window holds.

**A drag copies, never moves.** Dropping a station on the favourites keeps it
there through the library, which then redraws the list; a drag that reported
a move would have Qt take the dragged row out of its source afterwards.
"""

from __future__ import annotations

import pathlib
from collections.abc import Callable, Iterable

from PySide6.QtCore import QMimeData, QModelIndex, QObject, QPoint, Qt
from PySide6.QtGui import (
    QIcon,
    QImage,
    QPainter,
    QPixmap,
    QStandardItem,
    QStandardItemModel,
)

from stellody.domain.radio import Station
from stellody.ui.palette import Palette
from stellody.ui.station_tiles import fallback_tile
from stellody.ui.theme import HALF, Mode, palette_for

# Where an item keeps the station it stands for.
STATION_ROLE = Qt.ItemDataRole.UserRole
# What a dragged station travels as: its identity, one to a line.
STATION_MIME = "application/x-stellody-station"
SMOOTH = Qt.TransformationMode.SmoothTransformation
KEEP_ASPECT = Qt.AspectRatioMode.KeepAspectRatio

# A station with the name it is shown under, which a favourite may change.
Named = tuple[Station, str]
# A station that may be offline is drawn faint and says why, never hidden
# (RADIO.md item 43): faint enough to notice, still plainly the same station.
OFFLINE_OPACITY = 0.4
OFFLINE_TOOLTIP = "May be offline: it has not started the last few times it was played"
NO_TIP = ""


def _never(_uuid: str) -> bool:
    """No station is thought offline until the window says how to ask."""
    return False


def faded(picture: QPixmap) -> QPixmap:
    """The same picture drawn at `OFFLINE_OPACITY`."""
    canvas = QPixmap(picture.size())
    canvas.setDevicePixelRatio(picture.devicePixelRatio())
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    try:
        painter.setOpacity(OFFLINE_OPACITY)
        painter.drawPixmap(0, 0, picture)
    finally:
        painter.end()
    return canvas


def fitted(path: pathlib.Path, edge_px: int) -> QPixmap | None:
    """The picture fitted inside a square `edge_px` wide; None if unreadable."""
    image = QImage(str(path))
    if image.isNull():
        return None
    inner = image.scaled(edge_px, edge_px, KEEP_ASPECT, SMOOTH)
    canvas = QPixmap(edge_px, edge_px)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    try:
        corner = QPoint(
            (edge_px - inner.width()) // HALF, (edge_px - inner.height()) // HALF
        )
        painter.drawImage(corner, inner)
    finally:
        painter.end()
    return canvas


def station_of(where: QModelIndex) -> Station | None:
    """The station of the item at `where`; None off the items."""
    if not where.isValid():
        return None
    return where.data(STATION_ROLE)


def dragged_uuids(data: QMimeData) -> tuple[str, ...]:
    """The identities of the stations a drag carries; empty for anything else."""
    return tuple(bytes(data.data(STATION_MIME).data()).decode().split())


class StationPictures:
    """The logos held so far, the colours initials are drawn in and which
    stations may be offline (`offline`, the radio library's answer)."""

    def __init__(self) -> None:
        self.logos: dict[str, pathlib.Path] = {}
        self.palette: Palette = palette_for(Mode.LIGHT)
        self.offline: Callable[[str], bool] = _never

    def holds(self, uuid: str) -> bool:
        """Whether a logo is held for the station."""
        return uuid in self.logos

    def icon(self, station: Station, edge_px: int) -> QIcon:
        """The station's logo when held and readable, else its initials; faint
        for a station that may be offline."""
        path = self.logos.get(station.uuid)
        logo = None if path is None else fitted(path, edge_px)
        picture = (
            fallback_tile(station.name, edge_px, self.palette) if logo is None else logo
        )
        return QIcon(faded(picture) if self.offline(station.uuid) else picture)

    def tip(self, station: Station) -> str:
        """Why a station is drawn faint; nothing for one that is not."""
        return OFFLINE_TOOLTIP if self.offline(station.uuid) else NO_TIP


class StationModel(QStandardItemModel):
    """Stations as items, each pictured and named; a drag carries identities."""

    def __init__(
        self,
        picture: Callable[[Station], QIcon],
        item: Callable[[str], QStandardItem],
        parent: QObject | None = None,
        tip: Callable[[Station], str] = lambda _station: NO_TIP,
    ) -> None:
        super().__init__(parent)
        self._picture = picture
        self._item = item
        self._tip = tip

    def show(self, named: Iterable[Named], adding: bool = False) -> None:
        """Show these stations: after those shown when adding, else instead."""
        if not adding:
            self.clear()
        for station, name in named:
            line = self._item(name)
            line.setData(station, STATION_ROLE)
            self._dress(line, station)
            self.appendRow(line)

    def _dress(self, line: QStandardItem, station: Station) -> None:
        """Picture a line and say why it is faint, where it is."""
        line.setIcon(self._picture(station))
        line.setToolTip(self._tip(station))

    def stations(self) -> tuple[Station, ...]:
        """Every station shown, in order."""
        return tuple(
            self.item(row).data(STATION_ROLE) for row in range(self.rowCount())
        )

    def row_of(self, uuid: str) -> int | None:
        """The row showing the station `uuid`; None where it is not shown."""
        for row, station in enumerate(self.stations()):
            if station.uuid == uuid:
                return row
        return None

    def redraw(self, uuid: str | None = None) -> None:
        """Picture the station `uuid` again; every station when None."""
        for row in range(self.rowCount()):
            line = self.item(row)
            station = line.data(STATION_ROLE)
            if uuid is None or station.uuid == uuid:
                self._dress(line, station)

    def mimeTypes(self) -> list[str]:
        """A station travels as its identity alone."""
        return [STATION_MIME]

    def mimeData(self, indexes: list[QModelIndex]) -> QMimeData:
        """The identities of the stations dragged, one to a line."""
        data = QMimeData()
        uuids = dict.fromkeys(station_of(index).uuid for index in indexes)
        data.setData(STATION_MIME, "\n".join(uuids).encode())
        return data

    def supportedDragActions(self) -> Qt.DropAction:
        """A copy, so Qt never takes a dragged row out of its source."""
        return Qt.DropAction.CopyAction
