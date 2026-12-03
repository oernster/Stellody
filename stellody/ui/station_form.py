"""The form a station of the listener's own is added in (RADIO.md FR-R33).

A name and the address of its stream. The address is all a station needs: one
left unnamed is shown under its address. It will not add an address that is
not http or https, the only kinds a station is opened at; it says so beside
the field rather than after the press (as the shop form does).

Cancel stands alone on the left; Add on the right (Oliver's ruling, as in
every other dialog). The form decides nothing about the library: the window
reads `chosen` once it is accepted.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from stellody.domain.radio import is_stream_address
from stellody.shared import resources
from stellody.ui.dialogs import CLOSE_ICON, FirstStopDialog, title_label, wearing
from stellody.ui.theme import Mode, palette_for

TITLE = "Add a station"
NAME_LABEL = "&Name"
ADDRESS_LABEL = "Stream &address"
ADDRESS_HINT = "https://example.com/stream"
NOT_A_STREAM = "The address has to start with http:// or https://"
ADD_LABEL = "Add"
CANCEL_LABEL = "Cancel"
ADD_ICON = "save.png"
FORM_WIDTH_PX = 480


class StationForm(FirstStopDialog):
    """A name and a stream address for one station of the listener's own."""

    def __init__(self, mode: Mode = Mode.DARK, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.setMinimumWidth(FORM_WIDTH_PX)
        outer = QVBoxLayout(self)
        outer.addWidget(title_label(TITLE, self))
        fields = QFormLayout()
        self.name = QLineEdit(self)
        self.address = QLineEdit(self)
        self.address.setPlaceholderText(ADDRESS_HINT)
        self.problem = QLabel("", self)
        self.problem.setWordWrap(True)
        self.problem.setStyleSheet(f"color: {palette_for(mode).warning}")
        fields.addRow(NAME_LABEL, self.name)
        fields.addRow(ADDRESS_LABEL, self.address)
        fields.addRow("", self.problem)
        outer.addLayout(fields)
        outer.addLayout(self._buttons())

    def _buttons(self) -> QHBoxLayout:
        """Cancel alone on the left; Add on the right, made in that order
        because the keyboard ring follows the order they were made in."""
        row = QHBoxLayout()
        self.cancel_button = wearing(
            QPushButton(CANCEL_LABEL, self), resources.find_asset(CLOSE_ICON)
        )
        self.cancel_button.setAutoDefault(False)
        self.cancel_button.clicked.connect(self.reject)
        row.addWidget(self.cancel_button)
        row.addStretch()
        self.add_button = wearing(
            QPushButton(ADD_LABEL, self), resources.find_asset(ADD_ICON)
        )
        self.add_button.setDefault(True)
        self.add_button.clicked.connect(self.add)
        row.addWidget(self.add_button)
        return row

    def chosen(self) -> tuple[str, str]:
        """The name and the address as typed, the address trimmed."""
        return self.name.text(), self.address.text().strip()

    def add(self) -> None:
        """Accept a stream address; otherwise say what is wrong and stay."""
        if not is_stream_address(self.chosen()[1]):
            self.problem.setText(NOT_A_STREAM)
            self.address.setFocus()
            return
        self.problem.setText("")
        self.accept()
