"""The countries as flags, each with its English name beneath (FR-R44).

Shown in Radio mode's main area while the world button is crossed. The
every-country tile leads, then each country in the order a listener reads
them; `domain/radio_countries.py` says which and what they are called,
`shared/resources.py` which picture is which.

A flag is drawn at the art size the bottom strip offers (FR-R45), the size the
sleeves are drawn at, so the two grids are one choice rather than two.

The pictures are read at the size they are drawn at rather than whole: a
master is 1254 pixels square, so holding all eighteen as they are would cost
over a hundred megabytes for a grid drawn at a fifth of that. They are read
when the grid is first shown and again only when the size changes.

A pane rather than a control in its own right, so it wears no ring: the
current tile shows where the keyboard is (`test_focus_ring_selectors.py`).
"""

from __future__ import annotations

import math

from PySide6.QtCore import QModelIndex, QSize, Qt
from PySide6.QtGui import (
    QIcon,
    QImageReader,
    QPixmap,
    QStandardItem,
    QStandardItemModel,
)
from PySide6.QtWidgets import QListView, QWidget

from stellody.domain.radio_countries import flag_tiles
from stellody.shared import resources
from stellody.ui.window_parts import GRID_GAP_PX

# Where a tile keeps the directory code of the country it stands for.
CODE_ROLE = Qt.ItemDataRole.UserRole
# Room beneath a flag for its name: "United Arab Emirates" takes two lines at
# the smallest art size, so two are kept at every size and no grid reflows.
NAME_LINES = 2
NOT_YET_DRAWN = 0


def _read_at(code: str, edge_px: int) -> QIcon:
    """One flag read at `edge_px` square; an empty icon when it cannot be."""
    path = resources.flag_path(code)
    if path is None:
        return QIcon()
    reader = QImageReader(str(path))
    reader.setScaledSize(QSize(edge_px, edge_px))
    image = reader.read()
    if image.isNull():
        return QIcon()
    return QIcon(QPixmap.fromImage(image))


class FlagGrid(QListView):
    """Every country on offer as a flag, in the order a listener reads them."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("FlagGrid")
        self._tiles = QStandardItemModel(self)
        for country in flag_tiles():
            tile = QStandardItem(country.name)
            tile.setData(country.code, CODE_ROLE)
            tile.setEditable(False)
            tile.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
            self._tiles.appendRow(tile)
        self.setModel(self._tiles)
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setFlow(QListView.Flow.LeftToRight)
        self.setWrapping(True)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Static)
        self.setUniformItemSizes(True)
        self.setWordWrap(True)
        self.setEditTriggers(QListView.EditTrigger.NoEditTriggers)
        # Asked for by `show_size`; drawn once the grid is first on show.
        self._wanted_px = NOT_YET_DRAWN
        self._drawn_px = NOT_YET_DRAWN

    @property
    def drawn_px(self) -> int:
        """The size the flags were last read at; nought before the first time."""
        return self._drawn_px

    def code_at(self, where: QModelIndex) -> str | None:
        """The directory code of the tile at `where`; None off the tiles."""
        if not where.isValid():
            return None
        return where.data(CODE_ROLE)

    def show_size(self, edge_px: int) -> None:
        """Lay the tiles out for flags `edge_px` square, reading them if shown."""
        self._wanted_px = edge_px
        self.setIconSize(QSize(edge_px, edge_px))
        line = self.fontMetrics().lineSpacing()
        self.setGridSize(
            QSize(
                edge_px + GRID_GAP_PX,
                edge_px + line * NAME_LINES + GRID_GAP_PX,
            )
        )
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
        for row in range(self._tiles.rowCount()):
            tile = self._tiles.item(row)
            tile.setIcon(_read_at(tile.data(CODE_ROLE), edge))
        self._drawn_px = self._wanted_px
        self.doItemsLayout()
