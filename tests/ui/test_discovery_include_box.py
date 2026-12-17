"""FR-D85: the Include choices sit walled off at the foot of the genre grid.

Below the grid, they pushed the Discover dialog's buttons off a screen once a
few categories were open (Oliver, 2026-12-17). At the foot of the middle
column, they add nothing to the dialog's height while the first is longer.
"""

from __future__ import annotations

from discovery_wiring_support import Settings
from PySide6.QtWidgets import QApplication

from stellody.domain.genres import SEPARATOR
from stellody.ui.discovery_dialog import DiscoveryDialog
from stellody.ui.genre_folds import Folds
from stellody.ui.theme_panels import INCLUDE_BOX

FOLDS_KEY = "open"
# The categories open when the buttons went off the screen.
OPENED = ("Dance", "Electronic", "House", "Techno & Electro")


def opened_dialog() -> DiscoveryDialog:
    """The dialog with those categories open, shown so its layout settles."""
    settings = Settings()
    settings.set_setting(FOLDS_KEY, SEPARATOR.join(OPENED))
    dialog = DiscoveryDialog(folds=Folds(settings, FOLDS_KEY))
    dialog.show()
    QApplication.processEvents()
    return dialog


def test_the_choices_are_held_in_a_box_inside_the_grid() -> None:
    dialog = opened_dialog()
    assert dialog.include_box.objectName() == INCLUDE_BOX
    assert dialog.grid.isAncestorOf(dialog.include_box)
    for box in (
        dialog.include_box.credits,
        dialog.include_box.series,
        dialog.include_box.mixes,
        dialog.include_box.eps,
    ):
        assert dialog.include_box.isAncestorOf(box)
    assert dialog.include_box.isAncestorOf(dialog.include_box.unstated)


def test_with_categories_open_the_box_adds_no_height() -> None:
    dialog = opened_dialog()
    with_box = dialog.sizeHint().height()
    dialog.include_box.hide()
    QApplication.processEvents()
    assert dialog.sizeHint().height() == with_box
