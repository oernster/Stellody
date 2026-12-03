"""A country's stations, each its logo with its name beneath (FR-R50, FR-R54).

Drawn at the art size, as the flags and the sleeves are. A station whose logo
is not held yet (or has none worth showing) wears its initials on the
appearance's accent (`station_tiles.py`) until the logo arrives; most never
change. The pictures are the window's `StationPictures`, shared with the
sidebar (`station_model.py`).

The grid says when it has been scrolled to its end, which is when the next
page of stations is asked for (FR-R51); asking is the window's business. A
tile can be dragged onto the favourites (FR-R61) and offers a right-click
menu, which is the window's to fill.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QModelIndex, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QAbstractItemView, QWidget

from stellody.domain.radio import Station
from stellody.ui.covering import DEFAULT_COVER_SIZE
from stellody.ui.station_model import StationModel, StationPictures, station_of
from stellody.ui.tile_grid import TileGrid, name_tile


class StationGrid(TileGrid):
    """One country's stations, most popular first, as tiles."""

    # Scrolled to the last row: time to ask for more, if there is more.
    reached_end = Signal()

    def __init__(
        self, pictures: StationPictures, parent: QWidget | None = None
    ) -> None:
        super().__init__(
            parent, StationModel(self._picture, name_tile, tip=pictures.tip)
        )
        self.setObjectName("StationGrid")
        self._pictures = pictures
        self._edge_px = int(DEFAULT_COVER_SIZE)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        bar = self.verticalScrollBar()
        bar.valueChanged.connect(self._see_whether_at_end)
        bar.rangeChanged.connect(self._see_whether_at_end)
        self.lay_out(self._edge_px)

    def stations(self) -> tuple[Station, ...]:
        """Every station shown, in order."""
        return self.tiles.stations()

    def station_at(self, where: QModelIndex) -> Station | None:
        """The station of the tile at `where`; None off the tiles."""
        return station_of(where)

    def show_stations(self, stations: tuple[Station, ...], adding: bool) -> None:
        """Show these stations: after those shown when adding, else instead."""
        self.tiles.show(((station, station.name) for station in stations), adding)

    def redraw(self, uuid: str | None = None) -> None:
        """Picture the station `uuid` again; every station when None."""
        self.tiles.redraw(uuid)

    def show_size(self, edge_px: int) -> None:
        """Lay the tiles out for pictures `edge_px` square and redraw them."""
        self._edge_px = edge_px
        self.lay_out(edge_px)
        self.redraw()

    def _picture(self, station: Station) -> QIcon:
        """The station's picture at the art size, in device pixels."""
        edge = math.ceil(self._edge_px * self.devicePixelRatioF())
        return self._pictures.icon(station, edge)

    def _see_whether_at_end(self, *_changed: int) -> None:
        """Say so when the last row is in view of a grid that scrolls."""
        bar = self.verticalScrollBar()
        if bar.maximum() > 0 and bar.value() == bar.maximum():
            self.reached_end.emit()
