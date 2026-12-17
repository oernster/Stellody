"""The offer, made on Find, to keep a new selection as a taste profile. FR-D90.

A small box of its own rather than a field in the Discover dialog: the offer
comes once, at the moment the selection is used; either answer lets the run
start. Save stays disabled while the name is blank once trimmed (FR-D91);
Escape answers Not now, since closing a question is declining it.

Where profiles are saved already, the box also offers to update one of them
to this selection instead (FR-D102): a profile put back then changed, say by
setting years, is the same taste refined rather than a new one (Oliver,
2026-12-17). The profile suggested is chosen by the caller.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from stellody.domain.taste import usable_name
from stellody.ui.dialogs import FirstStopDialog, title_label

TITLE = "Save as a taste profile?"
ASK = (
    "Save this selection as a taste profile: the genres below, the Include "
    "boxes and the years. One choice then puts it all back."
)
NAME_HINT = "A name for this profile"
SAVE_LABEL = "Save"
NOT_NOW_LABEL = "Not now"
UPDATE_ASK = "Or update one already saved to this selection:"
UPDATE_LABEL = "Update"
# How the genres are listed under the question.
GENRE_JOIN = ", "


@dataclass(frozen=True, slots=True)
class Updating:
    """The answer naming a saved profile to update rather than a new name."""

    name: str


Answer = str | Updating | None


class SaveTasteDialog(FirstStopDialog):
    """Asks for a name to keep a selection under; else a profile to update."""

    def __init__(
        self,
        genres: tuple[str, ...],
        parent: QWidget | None = None,
        names: tuple[str, ...] = (),
        suggested: str | None = None,
    ) -> None:
        super().__init__(parent)
        self._updating = False
        self.setWindowTitle(TITLE)
        outer = QVBoxLayout(self)
        outer.addWidget(title_label(TITLE, self))
        question = QLabel(ASK, self)
        question.setWordWrap(True)
        outer.addWidget(question)
        listed = QLabel(GENRE_JOIN.join(genres), self)
        listed.setWordWrap(True)
        outer.addWidget(listed)
        self.name = QLineEdit(self)
        self.name.setPlaceholderText(NAME_HINT)
        self.name.textChanged.connect(self._name_changed)
        outer.addWidget(self.name)
        self.saved = QComboBox(self)
        self.saved.addItems(list(names))
        if suggested in names:
            self.saved.setCurrentText(suggested)
        self.update_button = QPushButton(UPDATE_LABEL, self)
        self.update_button.clicked.connect(self._update)
        if names:
            outer.addWidget(QLabel(UPDATE_ASK, self))
            beside = QHBoxLayout()
            beside.addWidget(self.saved, 1)
            beside.addWidget(self.update_button)
            outer.addLayout(beside)
        else:
            self.saved.hide()
            self.update_button.hide()
        row = QHBoxLayout()
        row.addStretch()
        self.not_now_button = QPushButton(NOT_NOW_LABEL, self)
        self.not_now_button.clicked.connect(self.reject)
        row.addWidget(self.not_now_button)
        self.save_button = QPushButton(SAVE_LABEL, self)
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self.accept)
        row.addWidget(self.save_button)
        outer.addLayout(row)
        self._name_changed()

    def _name_changed(self) -> None:
        """Offer Save only once there is a name to save under. FR-D91."""
        self.save_button.setEnabled(usable_name(self.name.text()) is not None)

    def _update(self) -> None:
        """Close as updating the profile shown."""
        self._updating = True
        super().accept()

    def accept(self) -> None:
        """Close as saved, unless there is no name, which Enter can still reach."""
        if usable_name(self.name.text()) is not None:
            self._updating = False
            super().accept()

    def answer(self) -> Answer:
        """The name given, the profile to update; None where declined."""
        if self.result() != self.DialogCode.Accepted:
            return None
        if self._updating:
            return Updating(self.saved.currentText())
        return usable_name(self.name.text())


def asked_name(
    parent: QWidget,
    genres: tuple[str, ...],
    names: tuple[str, ...] = (),
    suggested: str | None = None,
) -> Answer:
    """Show the offer and wait: a new name, a profile to update or None."""
    dialog = SaveTasteDialog(genres, parent, names, suggested)
    dialog.exec()
    return dialog.answer()
