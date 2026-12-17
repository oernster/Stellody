"""The Discover dialog stays on its screen with every category open.

With every fold open it wanted more height than a screen has and ran its
buttons off the bottom (Oliver, 2026-12-17). Its height is now capped to its
screen and the genres scroll inside it; the buttons below stay in reach.
"""

from __future__ import annotations

from discovery_wiring_support import Settings
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from stellody.domain.genres import MAINS, SEPARATOR
from stellody.ui.discovery_dialog import DiscoveryDialog
from stellody.ui.genre_folds import Folds
from stellody.ui.scrolling_column import WholeScroll

FOLDS_KEY = "open"
# What Qt holds as no maximum at all.
QWIDGETSIZE_MAX = (1 << 24) - 1
# A short screen, stood in so the test does not hang on the test machine's
# fonts: every category open wants more than this.
SHORT_SCREEN = QRect(0, 0, 4000, 640)
# A screen no dialog here could outgrow, whatever the fonts.
TALL_SCREEN = QRect(0, 0, 4000, 4000)
MANY_LINES = 10


def shown(
    opened: tuple[str, ...], monkeypatch, room: QRect = SHORT_SCREEN
) -> DiscoveryDialog:
    """The dialog on this screen with these categories open, settled."""
    monkeypatch.setattr(DiscoveryDialog, "screen_room", lambda _self: room)
    settings = Settings()
    settings.set_setting(FOLDS_KEY, SEPARATOR.join(opened))
    dialog = DiscoveryDialog(folds=Folds(settings, FOLDS_KEY))
    dialog.show()
    QApplication.processEvents()
    return dialog


def assert_on_screen(dialog: DiscoveryDialog) -> None:
    """The window top to bottom and its Find button inside the screen."""
    frame = dialog.frameGeometry()
    assert SHORT_SCREEN.top() <= frame.top()
    assert frame.bottom() <= SHORT_SCREEN.bottom()
    button = dialog.find_button
    assert button.mapToGlobal(button.rect().bottomLeft()).y() <= (SHORT_SCREEN.bottom())


def test_every_category_open_fits_the_screen(monkeypatch) -> None:
    dialog = shown(MAINS, monkeypatch)
    # Not vacuous: it wants more than the screen has.
    assert dialog.sizeHint().height() > SHORT_SCREEN.height()
    assert_on_screen(dialog)


def test_opening_every_category_while_shown_stays_on_screen(monkeypatch) -> None:
    dialog = shown((), monkeypatch)
    for group in dialog.grid.groups.values():
        group.set_open(True)
    QApplication.processEvents()
    assert dialog.sizeHint().height() > SHORT_SCREEN.height()
    assert_on_screen(dialog)


def test_with_room_to_spare_it_opens_whole(monkeypatch) -> None:
    """Nothing scrolls while the screen has room for all of it."""
    dialog = shown((), monkeypatch, TALL_SCREEN)
    assert dialog.sizeHint().height() < TALL_SCREEN.height()
    assert dialog.height() == dialog.sizeHint().height()


def test_with_no_screen_nothing_is_capped(monkeypatch) -> None:
    monkeypatch.setattr(DiscoveryDialog, "screen", lambda _self: None)
    dialog = DiscoveryDialog()
    dialog.keep_within_screen()
    assert dialog.maximumHeight() == QWIDGETSIZE_MAX


def test_a_whole_scroll_asks_again_for_what_is_added_later() -> None:
    held = QWidget()
    column = QVBoxLayout(held)
    # Enough to stand above the least a scroll area ever asks for.
    for line in range(MANY_LINES):
        column.addWidget(QLabel(str(line)))
    host = QWidget()
    QVBoxLayout(host).addWidget(WholeScroll(held, host))
    host.show()
    QApplication.processEvents()
    # Read through the host's layout, which keeps what it was last told.
    before = host.layout().itemAt(0).sizeHint().height()
    column.addWidget(QLabel("second"))
    QApplication.processEvents()
    assert host.layout().itemAt(0).sizeHint().height() > before
