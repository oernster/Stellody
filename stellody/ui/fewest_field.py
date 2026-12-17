"""The fewest tracks an offered album may hold, as the Discover dialog asks it.

FR-D100. A plain text field rather than a spin box, for the reason the year
fields give: empty means no minimum, which a spin box cannot say, while a
field taking digits alone cannot hold anything that is not a length. Nought
reads as empty does, since an album of no tracks is no minimum either.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QWidget

from stellody.domain.album_length import ANY_LENGTH
from stellody.ui.year_fields import YEAR_FIELD_PX

FEWEST_LABEL = "Fewest tracks per album"
# Said in an empty field: every length, EPs and singles' worth included.
ANY_LENGTH_HINT = "any"
# Two digits: no album worth a minimum of its own runs to three.
TRACK_DIGITS = 2
MOST_TRACKS = 10**TRACK_DIGITS - 1


class FewestField(QWidget):
    """Fewest tracks per album: one optional number.

    The row takes no focus and wears no ring; the field does.
    """

    changed = Signal()

    def __init__(self, fewest: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel(FEWEST_LABEL, self))
        self.field = QLineEdit(self)
        self.field.setPlaceholderText(ANY_LENGTH_HINT)
        self.field.setMaxLength(TRACK_DIGITS)
        self.field.setValidator(QIntValidator(ANY_LENGTH, MOST_TRACKS, self.field))
        # The width of the year fields above, so the two rows line up.
        self.field.setFixedWidth(YEAR_FIELD_PX)
        self.put(fewest)
        self.field.textChanged.connect(self.changed)
        row.addWidget(self.field)
        row.addStretch()

    def fewest(self) -> int:
        """The minimum typed; no minimum where the field is empty."""
        text = self.field.text()
        return int(text) if text.isdigit() else ANY_LENGTH

    def put(self, fewest: int) -> None:
        """Show this minimum; no minimum shows as an empty field."""
        self.field.setText("" if fewest <= ANY_LENGTH else str(fewest))
