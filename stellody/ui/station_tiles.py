"""The tile a station without a usable logo is drawn as (RADIO.md FR-R37).

Many stations carry no favicon, a broken one or one too small to show. Such a
station is drawn as its initials on the accent colour, from the palette of the
appearance in use, so it sits with the album art in light and dark alike. The
size is the art size the listener chose; nothing here holds a colour value.
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap

from stellody.domain.radio_library import initials
from stellody.ui.palette import Palette

# How round the corners are, as a share of the edge.
CORNER_SHARE = 0.12
# How tall the letters are, as a share of the edge.
LETTER_SHARE = 0.38


def fallback_tile(name: str, edge_px: int, palette: Palette) -> QPixmap:
    """A square tile `edge_px` wide naming the station by its initials."""
    tile = QPixmap(edge_px, edge_px)
    tile.fill(Qt.GlobalColor.transparent)
    painter = QPainter(tile)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(palette.accent))
        corner = edge_px * CORNER_SHARE
        painter.drawRoundedRect(QRectF(0, 0, edge_px, edge_px), corner, corner)
        font = QFont()
        font.setPixelSize(max(1, round(edge_px * LETTER_SHARE)))
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(palette.on_accent))
        painter.drawText(
            QRectF(0, 0, edge_px, edge_px),
            Qt.AlignmentFlag.AlignCenter,
            initials(name),
        )
    finally:
        painter.end()
    return tile
