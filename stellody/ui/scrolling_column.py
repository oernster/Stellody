"""A scrollable column of controls that is never itself a stop on the ring.

Shared by the repairs dialog, the taste profiles list and the Discover
dialog's genres. The controls inside it are what a reader tabs to, so the area
holding them has nothing of its own to offer and takes no focus, nor does its
viewport: a scroll area takes focus from Tab and from a click by default,
which is the rule every pane in this application refuses.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QSize, Qt
from PySide6.QtWidgets import QFrame, QScrollArea, QStyle, QVBoxLayout, QWidget


def _unfocused(area: QScrollArea) -> QScrollArea:
    """This area resizing what it holds and taking no focus, itself or its view."""
    area.setWidgetResizable(True)
    area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    area.viewport().setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return area


def scrolling_column(parent: QWidget) -> tuple[QScrollArea, QVBoxLayout]:
    """A scroll area taking no focus, with the column its controls go in."""
    area = _unfocused(QScrollArea(parent))
    inner = QWidget(area)
    column = QVBoxLayout(inner)
    column.setContentsMargins(0, 0, 0, 0)
    area.setWidget(inner)
    return area, column


class WholeScroll(QScrollArea):
    """A scroll area asking for all of what it holds, scrolling only when cut.

    A plain scroll area asks for a fixed share of the screen whatever it holds,
    so a dialog laid out round one opens scrolled with room to spare. This one
    asks for the whole of its widget, so it looks like no scroll area at all
    until its window is held shorter, as the Discover dialog is by its screen
    (Oliver, 2026-12-17). Room for the scroll bar is asked for always, so the
    bar appearing never squeezes what it holds.
    """

    def __init__(self, held: QWidget, parent: QWidget) -> None:
        super().__init__(parent)
        _unfocused(self)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setWidget(held)
        held.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Ask again whenever what is held is laid out anew.

        Its layout settling is the only word that it grew or shrank: a control
        added to it after it was put here, a category folded. Measured on
        2026-12-17, the Include box added after went unasked for and was cut.
        """
        if watched is self.widget() and event.type() == QEvent.Type.LayoutRequest:
            self.updateGeometry()
        return super().eventFilter(watched, event)

    def sizeHint(self) -> QSize:
        wanted = self.widget().sizeHint()
        bar = self.style().pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent)
        return QSize(wanted.width() + bar, wanted.height())
