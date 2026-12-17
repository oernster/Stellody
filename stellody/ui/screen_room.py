"""A dialog centred on the screen it is on, never taller than that screen.

The Discover dialog grows as categories open; with enough of them open it ran
past the bottom of the screen and took its buttons with it (Oliver,
2026-12-17). Its height is therefore capped to the room the screen leaves and
it stands centred in that room, so no screen it opens on, large or small,
leaves any of it off (Oliver, 2026-12-17). What it holds that is too tall
scrolls inside it (`scrolling_column.WholeScroll`) rather than being cut.

**It grows before anything scrolls.** Whenever what it holds asks for another
size it takes the height wanted, up to the cap. A fold asked by resizing the
window itself; a line of words did not: measured on 2026-12-17, a tick bringing
the two-line price note left the window as it was, the note taken out of the
genres, which then scrolled on a screen with room to spare.

Checked on showing and on every resize. The cap is room for the content alone:
the room a screen leaves is for a whole window, title bar and frame included,
so what those cost is taken off as Qt reports it once the window exists.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QRect

from stellody.ui.dialogs import FirstStopDialog
from stellody.ui.theme import HALF


class ScreenHeldDialog(FirstStopDialog):
    """A first-stop dialog never taller than its screen and centred on it."""

    def screen_room(self) -> QRect | None:
        """The room its screen leaves; None with no screen. A test stands in."""
        screen = self.screen()
        return screen.availableGeometry() if screen is not None else None

    def keep_within_screen(self) -> None:
        """Cap the height to the screen's room; stand centred in that room.

        Moved only once shown: measured on 2026-12-17, a dialog not yet placed
        reads a frame above the screen's top; moving it then kept it from being
        placed at all.
        """
        room = self.screen_room()
        if room is None:
            return
        frame = self.frameGeometry()
        self.setMaximumHeight(room.height() - (frame.height() - self.height()))
        if not self.isVisible():
            return
        frame = self.frameGeometry()
        left = room.left() + (room.width() - frame.width()) // HALF
        top = room.top() + (room.height() - frame.height()) // HALF
        self.move(max(room.left(), left), max(room.top(), top))

    def adjustSize(self) -> None:
        """Take the height wanted, up to the cap; not two thirds of the screen.

        Qt's own fitting holds a window to two thirds of its screen whenever
        what it holds could be shorter, which a scrolled part makes true:
        measured on 2026-12-17, 948 wanted on an 800 high screen opened at
        533 and scrolled with room to spare. Its width is left as Qt fits it.
        """
        super().adjustSize()
        self.resize(self.width(), self.wanted_height())

    def wanted_height(self) -> int:
        """The height what it holds wants at the width it has.

        Asked of the layout at that width where it can say, since a wrapped
        line of words is as many lines as the width makes it: measured on
        2026-12-17, the price note needed 603 at the dialog's width while its
        size hint said 589; the 14 between them scrolled the genres.
        """
        if self.hasHeightForWidth():
            return self.heightForWidth(self.width())
        return self.sizeHint().height()

    def event(self, event: QEvent) -> bool:
        """Once shown, take the size wanted whenever what it holds asks again."""
        handled = super().event(event)
        asked = event.type() == QEvent.Type.LayoutRequest and self.isVisible()
        if asked and self.height() != min(self.wanted_height(), self.maximumHeight()):
            self.adjustSize()
        return handled

    def showEvent(self, event) -> None:
        """Capped, then grown to what it wants, then centred."""
        super().showEvent(event)
        self.keep_within_screen()
        self.adjustSize()
        self.keep_within_screen()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.keep_within_screen()
