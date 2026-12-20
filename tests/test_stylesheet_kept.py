"""The suite's rule that a stylesheet never outlives the test that set it.

What it guards is in `stylesheet_kept.py`: the setup program's sheet, left on
the shared application, shrank the discovery bars in whichever test followed.
"""

from __future__ import annotations

from PySide6.QtWidgets import QApplication

from installer import theme
from stellody.ui.theme import Mode
from tests.stylesheet_kept import stylesheet_kept

STANDING = "QWidget { color: #123456; }"


def test_a_sheet_set_inside_is_gone_on_the_way_out(
    application: QApplication,
) -> None:
    """The setup program's own sheet, the one that did the damage."""
    application.setStyleSheet(STANDING)
    try:
        with stylesheet_kept():
            application.setStyleSheet(theme.installer_stylesheet(Mode.DARK))
        assert application.styleSheet() == STANDING
    finally:
        application.setStyleSheet("")


def test_a_sheet_left_alone_is_left_alone(application: QApplication) -> None:
    """Nothing changed inside, nothing is set on the way out."""
    application.setStyleSheet(STANDING)
    try:
        with stylesheet_kept():
            pass
        assert application.styleSheet() == STANDING
    finally:
        application.setStyleSheet("")
