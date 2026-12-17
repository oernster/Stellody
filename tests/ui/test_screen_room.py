"""The Discover dialog stays on its screen with every category open.

With every fold open it wanted more height than a screen has and ran its
buttons off the bottom (Oliver, 2026-12-17). Its height is now capped to its
screen and the genres scroll inside it; the buttons below stay in reach.
"""

from __future__ import annotations

import pytest
from discovery_wiring_support import Settings
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from stellody.application.compilation_cost import Cost
from stellody.domain.genres import MAINS, SEPARATOR
from stellody.domain.including import WIDEST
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
# The series count in Oliver's screenshot.
ELEVEN = 11
# A screen not at the origin, so a centre measured from 0 shows.
OFF_CENTRE_SCREEN = QRect(300, 200, 3000, 2000)
# The smallest room likely: a 13 inch laptop, 1920 by 1080 at 150 per cent
# (or 4K at 300), less the taskbar.
LAPTOP_SCREEN = QRect(0, 0, 1280, 672)
# Oliver's 34 inch ultrawide, measured on 2026-12-17.
ULTRAWIDE_SCREEN = QRect(0, 0, 3440, 1392)
# Halving an odd size leaves a pixel either way.
ROUNDING_PX = 1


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


def assert_on_screen(dialog: DiscoveryDialog, room: QRect = SHORT_SCREEN) -> None:
    """The whole window and its Find button inside the screen."""
    assert room.contains(dialog.frameGeometry())
    button = dialog.find_button
    assert room.contains(button.mapToGlobal(button.rect().bottomRight()))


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
    assert dialog.height() == dialog.wanted_height()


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


def eleven_series(_ticked, _including) -> Cost:
    """A price giving the two-line note of Oliver's screenshot."""
    return Cost(names=0, seconds=0, series=ELEVEN)


def test_a_note_arriving_on_a_tick_grows_the_dialog_rather_than_scrolling(
    monkeypatch,
) -> None:
    """Reported by Oliver on 2026-12-17: a tick with room to spare left the
    genres scrolling, the note it brought taken out of their height."""
    monkeypatch.setattr(DiscoveryDialog, "screen_room", lambda _self: TALL_SCREEN)
    dialog = DiscoveryDialog(cost=eleven_series, including=WIDEST)
    dialog.show()
    QApplication.processEvents()
    assert not dialog.cost_line.text()
    dialog.grid.set_chosen(("Drum n Bass",))
    QApplication.processEvents()
    assert dialog.cost_line.text(), "not vacuous: the tick brought a note"
    assert dialog.genres.verticalScrollBar().maximum() == 0
    assert dialog.height() == dialog.wanted_height()


def test_it_stands_centred_on_its_screen_as_it_grows(monkeypatch) -> None:
    """Oliver, 2026-12-17: always centred, so it never runs off."""
    dialog = shown((), monkeypatch, OFF_CENTRE_SCREEN)
    assert_centred(dialog)
    for group in dialog.grid.groups.values():
        group.set_open(True)
    QApplication.processEvents()
    assert_centred(dialog)


def assert_centred(dialog: DiscoveryDialog, room: QRect = OFF_CENTRE_SCREEN) -> None:
    """The window frame's centre on the screen's, to the pixel Qt rounds."""
    centre, middle = dialog.frameGeometry().center(), room.center()
    assert abs(centre.x() - middle.x()) <= ROUNDING_PX
    assert abs(centre.y() - middle.y()) <= ROUNDING_PX


@pytest.mark.parametrize("room", (LAPTOP_SCREEN, ULTRAWIDE_SCREEN))
def test_every_category_open_on_a_real_size_of_screen(monkeypatch, room) -> None:
    """Oliver, 2026-12-17: from a 13 inch laptop to a 34 inch ultrawide."""
    dialog = shown(MAINS, monkeypatch, room)
    assert_on_screen(dialog, room)
    assert_centred(dialog, room)
    if dialog.genres.verticalScrollBar().maximum():
        assert dialog.height() == dialog.maximumHeight(), "scrolls only when full"
