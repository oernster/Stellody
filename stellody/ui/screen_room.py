"""A dialog held inside the screen it is on, however much it is asked to hold.

The Discover dialog grows as categories open; with enough of them open it ran
past the bottom of the screen and took its buttons with it (Oliver,
2026-12-17). Its height is therefore capped to the room the screen leaves;
whatever overhangs the bottom is lifted back up. What it holds that is too
tall scrolls inside it (`scrolling_column.WholeScroll`) rather than being cut.

Checked on showing and on every resize, since a fold opened or closed resizes
the dialog through `adjustSize`. The cap is room for the content alone: the
room a screen leaves is for a whole window, title bar and frame included, so
what those cost is taken off as Qt reports it once the window exists.
"""

from __future__ import annotations

from PySide6.QtCore import QRect

from stellody.ui.dialogs import FirstStopDialog


class ScreenHeldDialog(FirstStopDialog):
    """A first-stop dialog never taller than its screen nor hanging off it."""

    def screen_room(self) -> QRect | None:
        """The room its screen leaves; None with no screen. A test stands in."""
        screen = self.screen()
        return screen.availableGeometry() if screen is not None else None

    def keep_within_screen(self) -> None:
        """Cap the height to the screen's room; lift a bottom that overhangs.

        Only an overhanging bottom moves it: measured on 2026-12-17, a dialog
        not yet placed reads a frame above the screen's top; moving it
        then kept it from being placed at all.
        """
        room = self.screen_room()
        if room is None:
            return
        frame = self.frameGeometry()
        self.setMaximumHeight(room.height() - (frame.height() - self.height()))
        frame = self.frameGeometry()
        if frame.bottom() > room.bottom():
            top = max(room.top(), room.bottom() + 1 - frame.height())
            self.move(frame.left(), top)

    def adjustSize(self) -> None:
        """Take the height wanted, up to the cap; not two thirds of the screen.

        Qt's own fitting holds a window to two thirds of its screen whenever
        what it holds could be shorter, which a scrolled part makes true:
        measured on 2026-12-17, 948 wanted on an 800 high screen opened at
        533 and scrolled with room to spare. Its width is left as Qt fits it.
        """
        super().adjustSize()
        self.resize(self.width(), self.sizeHint().height())

    def showEvent(self, event) -> None:
        """Capped, then grown to what it wants, then lifted if that overhangs."""
        super().showEvent(event)
        self.keep_within_screen()
        self.adjustSize()
        self.keep_within_screen()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.keep_within_screen()
