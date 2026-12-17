"""The Discover dialog's Include choices, walled off in one framed box. FR-D85.

Its own module since the box became a thing of its own: framed, standing at
the foot of the genre grid's middle column so open categories cannot push the
dialog's buttons off a screen (Oliver, 2026-12-17). It says what is ticked
and takes back what a profile puts; remembering and pricing stay with the
dialog, which hears of every change through `changed`.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from stellody.domain.including import Including
from stellody.ui.ringed_check import RingedCheckBox
from stellody.ui.theme_panels import INCLUDE_BOX

# The boxes that say what else a run takes in, under one heading.
# Ruled by Oliver on 2026-10-02: one box used to mean the first two. FR-D85.
INCLUDE_HEADING = "Include:"
# The artists on compilations. FR-D51. Named for what such albums are filed
# under, since that is what somebody will look for.
CREDITS_LABEL = "Artists on compilations (Various Artists)"
# The other volumes of the compilations held. FR-D69, FR-D82.
SERIES_LABEL = "Other volumes of series"
# DJ mixes in an artist's own list. FR-D80.
MIXES_LABEL = "DJ mixes"
# EPs, whatever their length; left out unless ticked. FR-D101.
EPS_LABEL = "EPs"
# Albums the catalogue states no track count for, else left out. FR-D100.
UNSTATED_LABEL = "Albums with no stated track count"


class IncludeBox(QFrame):
    """The five Include boxes under their heading, in a frame taking no focus."""

    changed = Signal()

    def __init__(self, including: Including, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName(INCLUDE_BOX)
        self._column = QVBoxLayout(self)
        self._column.addWidget(QLabel(INCLUDE_HEADING, self))
        # Made in the order Tab reaches them.
        self.credits = self._choice(CREDITS_LABEL, including.credits)
        self.series = self._choice(SERIES_LABEL, including.series)
        self.mixes = self._choice(MIXES_LABEL, including.mixes)
        self.eps = self._choice(EPS_LABEL, including.eps)
        self.unstated = self._choice(UNSTATED_LABEL, including.unstated)

    def _choice(self, label: str, ticked: bool) -> RingedCheckBox:
        """One box, saying when it is moved."""
        box = RingedCheckBox(label, self)
        box.setChecked(ticked)
        box.toggled.connect(lambda _on: self.changed.emit())
        self._column.addWidget(box)
        return box

    def including(self, fewest_tracks: int) -> Including:
        """What the boxes say to take in, with the fewest tracks beside them.

        FR-D85, FR-D100, FR-D101.
        """
        return Including(
            credits=self.credits.isChecked(),
            series=self.series.isChecked(),
            mixes=self.mixes.isChecked(),
            fewest_tracks=fewest_tracks,
            unstated=self.unstated.isChecked(),
            eps=self.eps.isChecked(),
        )

    def put(self, including: Including) -> None:
        """Tick the boxes as these choices say. FR-D89."""
        self.credits.setChecked(including.credits)
        self.series.setChecked(including.series)
        self.mixes.setChecked(including.mixes)
        self.eps.setChecked(including.eps)
        self.unstated.setChecked(including.unstated)
