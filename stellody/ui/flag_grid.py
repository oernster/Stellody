"""The countries as flags, each with its English name beneath (FR-R44).

Shown in Radio mode's main area while the world button is crossed. The
every-country tile leads, then each country in the order a listener reads
them; `domain/radio_countries.py` says which and what they are called,
`shared/resources.py` which picture is which.

A flag is drawn at the art size the bottom strip offers (FR-R45), the size the
sleeves are drawn at, so the two grids are one choice rather than two.

The pictures are read at the size they are drawn at rather than whole, so
eighteen of them cost what the grid shows rather than what the files hold.
They are read when the grid is first shown and again only when the size
changes.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QModelIndex, QSize, Qt
from PySide6.QtGui import QIcon, QImageReader, QPixmap
from PySide6.QtWidgets import QWidget

from stellody.domain.radio_countries import Country, flag_tiles
from stellody.shared import resources
from stellody.ui.tile_grid import TileGrid, name_tile

# Where a tile keeps the country it stands for.
COUNTRY_ROLE = Qt.ItemDataRole.UserRole
NOT_YET_DRAWN = 0


def read_at(path, edge_px: int) -> QIcon:
    """One picture read at `edge_px` square; an empty icon when it cannot be."""
    if path is None:
        return QIcon()
    reader = QImageReader(str(path))
    reader.setScaledSize(QSize(edge_px, edge_px))
    image = reader.read()
    if image.isNull():
        return QIcon()
    return QIcon(QPixmap.fromImage(image))


class FlagGrid(TileGrid):
    """Every country on offer as a flag, in the order a listener reads them."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("FlagGrid")
        for country in flag_tiles():
            tile = name_tile(country.name)
            tile.setData(country, COUNTRY_ROLE)
            self.tiles.appendRow(tile)
        # Asked for by `show_size`; drawn once the grid is first on show.
        self._wanted_px = NOT_YET_DRAWN
        self._drawn_px = NOT_YET_DRAWN

    @property
    def drawn_px(self) -> int:
        """The size the flags were last read at; nought before the first time."""
        return self._drawn_px

    def country_at(self, where: QModelIndex) -> Country | None:
        """The country of the tile at `where`; None off the tiles."""
        if not where.isValid():
            return None
        return where.data(COUNTRY_ROLE)

    def code_at(self, where: QModelIndex) -> str | None:
        """The directory code of the tile at `where`; None off the tiles."""
        country = self.country_at(where)
        return None if country is None else country.code

    def show_size(self, edge_px: int) -> None:
        """Lay the tiles out for flags `edge_px` square, reading them if shown."""
        self._wanted_px = edge_px
        self.lay_out(edge_px)
        if self.isVisible():
            self._draw()

    def showEvent(self, event) -> None:
        """Read the flags the first time they are wanted at this size."""
        super().showEvent(event)
        self._draw()

    def _draw(self) -> None:
        """Read every flag at the size wanted, unless it is already that size.

        Read at the device's own pixels rather than the layout's, so a flag on
        a scaled display is as sharp as a sleeve beside it would be.
        """
        if self._wanted_px in (NOT_YET_DRAWN, self._drawn_px):
            return
        edge = math.ceil(self._wanted_px * self.devicePixelRatioF())
        for row in range(self.tiles.rowCount()):
            tile = self.tiles.item(row)
            code = tile.data(COUNTRY_ROLE).code
            tile.setIcon(read_at(resources.flag_path(code), edge))
        self._drawn_px = self._wanted_px
        self.doItemsLayout()
