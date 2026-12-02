"""A grid of square pictures with a name beneath each, at the art size.

Radio mode draws two of these, the flags and a country's stations, the same
way: so the layout is written once here rather than kept alike in both.

A pane rather than a control in its own right, so it wears no ring: the
current tile shows where the keyboard is (`test_focus_ring_selectors.py`).
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtWidgets import QListView, QWidget

from stellody.ui.window_parts import GRID_GAP_PX

# Room beneath a picture for its name: "United Arab Emirates" takes two lines
# at the smallest art size, so two are kept at every size and no grid reflows.
NAME_LINES = 2


def name_tile(name: str) -> QStandardItem:
    """One tile, named and centred beneath its picture, never edited."""
    tile = QStandardItem(name)
    tile.setEditable(False)
    tile.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
    return tile


class TileGrid(QListView):
    """Square pictures, left to right then down, each named beneath."""

    def __init__(
        self,
        parent: QWidget | None = None,
        tiles: QStandardItemModel | None = None,
    ) -> None:
        super().__init__(parent)
        self.tiles = QStandardItemModel(self) if tiles is None else tiles
        self.tiles.setParent(self)
        self.setModel(self.tiles)
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setFlow(QListView.Flow.LeftToRight)
        self.setWrapping(True)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Static)
        self.setUniformItemSizes(True)
        self.setWordWrap(True)
        self.setEditTriggers(QListView.EditTrigger.NoEditTriggers)

    def lay_out(self, edge_px: int) -> None:
        """Space the tiles for pictures `edge_px` square with their names."""
        self.setIconSize(QSize(edge_px, edge_px))
        line = self.fontMetrics().lineSpacing()
        self.setGridSize(
            QSize(
                edge_px + GRID_GAP_PX,
                edge_px + line * NAME_LINES + GRID_GAP_PX,
            )
        )
