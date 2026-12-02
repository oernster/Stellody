"""A country's stations, each its logo with its name beneath (FR-R50, FR-R54).

Drawn at the art size, as the flags and the sleeves are. A station whose logo
is not held yet (or has none worth showing) wears its initials on the
appearance's accent (`station_tiles.py`) until the logo arrives; most never
change. A logo is fitted inside the square rather than stretched to it,
since a station's favicon is whatever shape its broadcaster drew.

The grid says when it has been scrolled to its end, which is when the next
page of stations is asked for (FR-R51); asking is the window's business.
"""

from __future__ import annotations

import math
import pathlib

from PySide6.QtCore import QModelIndex, QPoint, Qt, Signal
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from stellody.domain.radio import Station
from stellody.ui.covering import DEFAULT_COVER_SIZE
from stellody.ui.palette import Palette
from stellody.ui.station_tiles import fallback_tile
from stellody.ui.theme import HALF, Mode, palette_for
from stellody.ui.tile_grid import TileGrid, name_tile

# Where a tile keeps the station it stands for.
STATION_ROLE = Qt.ItemDataRole.UserRole
SMOOTH = Qt.TransformationMode.SmoothTransformation
KEEP_ASPECT = Qt.AspectRatioMode.KeepAspectRatio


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


class StationGrid(TileGrid):
    """One country's stations, most popular first, as tiles."""

    # Scrolled to the last row: time to ask for more, if there is more.
    reached_end = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("StationGrid")
        self._edge_px = int(DEFAULT_COVER_SIZE)
        self._palette: Palette = palette_for(Mode.LIGHT)
        self._logos: dict[str, pathlib.Path] = {}
        bar = self.verticalScrollBar()
        bar.valueChanged.connect(self._see_whether_at_end)
        bar.rangeChanged.connect(self._see_whether_at_end)
        self.lay_out(self._edge_px)

    def stations(self) -> tuple[Station, ...]:
        """Every station shown, in order."""
        return tuple(
            self.tiles.item(row).data(STATION_ROLE)
            for row in range(self.tiles.rowCount())
        )

    def station_at(self, where: QModelIndex) -> Station | None:
        """The station of the tile at `where`; None off the tiles."""
        if not where.isValid():
            return None
        return where.data(STATION_ROLE)

    def show_stations(self, stations: tuple[Station, ...], adding: bool) -> None:
        """Show these stations: after those shown when adding, else instead."""
        if not adding:
            self.tiles.clear()
        for station in stations:
            tile = name_tile(station.name)
            tile.setData(station, STATION_ROLE)
            tile.setIcon(self._picture(station))
            self.tiles.appendRow(tile)

    def show_logo(self, uuid: str, path: pathlib.Path | None) -> None:
        """Draw a station's logo now it is held; nothing changes for None."""
        if path is None:
            return
        self._logos[uuid] = path
        for row in range(self.tiles.rowCount()):
            tile = self.tiles.item(row)
            station = tile.data(STATION_ROLE)
            if station.uuid == uuid:
                tile.setIcon(self._picture(station))

    def show_size(self, edge_px: int) -> None:
        """Lay the tiles out for pictures `edge_px` square and redraw them."""
        self._edge_px = edge_px
        self.lay_out(edge_px)
        self._redraw()

    def show_appearance(self, palette: Palette) -> None:
        """Redraw the initials tiles in this appearance's colours."""
        self._palette = palette
        self._redraw()

    def _redraw(self) -> None:
        """Give every tile its picture again at the size and colours in force."""
        for row in range(self.tiles.rowCount()):
            tile = self.tiles.item(row)
            tile.setIcon(self._picture(tile.data(STATION_ROLE)))

    def _picture(self, station: Station) -> QIcon:
        """The station's logo when held and readable, else its initials."""
        edge = math.ceil(self._edge_px * self.devicePixelRatioF())
        path = self._logos.get(station.uuid)
        logo = None if path is None else fitted(path, edge)
        if logo is not None:
            return QIcon(logo)
        return QIcon(fallback_tile(station.name, edge, self._palette))

    def _see_whether_at_end(self, *_changed: int) -> None:
        """Say so when the last row is in view of a grid that scrolls."""
        bar = self.verticalScrollBar()
        if bar.maximum() > 0 and bar.value() == bar.maximum():
            self.reached_end.emit()
