"""Pulsing an amber ring round a tray button, to say the cause is here.

Asked for by Oliver on 2026-12-08, after a search answered nothing because a
filter left on from earlier was hiding the album. The button was held down,
which says a filter is on; nothing said it was the reason for an empty
answer. A line on the status bar says so in words; this points at it.

**Not a fourth ring state.** The house has three (none at rest, green while
hovered or focused, red while disabled). This is a signal with an end, gone
after its pulses, so it never describes what the button IS. Amber rather than
green, since a hue the keyboard's ring never wears is what keeps the two from
being read as one another.

**The stylesheet draws it; this only says when.** A dynamic property is set
and the style asked to read it again, so the ring is the tray button's own
border at its own width and gaining it never reflows the tray.

The rhythm is the row flash's, so the two pulses in the window keep one time.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import QWidget

from stellody.ui.flashing import HALF_CYCLE_MS, TURNS_PER_PULSE

# Three, as Oliver asked: once more than the row flash, since this points at a
# cause somebody is not looking for rather than at a result they are.
PULSES = 3
TURNS = PULSES * TURNS_PER_PULSE
# What the stylesheet reads. The property is cleared rather than set to
# something else, so a button at rest carries nothing the sheet could match.
PULSE_PROPERTY = "pulse"
PULSE_ON = "on"


class ButtonPulse(QObject):
    """Rings one button in amber a few times, then leaves it as it was."""

    def __init__(self, button: QWidget, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._button = button
        self._timer = QTimer(self)
        self._timer.setInterval(HALF_CYCLE_MS)
        self._timer.timeout.connect(self._turn)
        self._lit = False
        self._left = 0

    @property
    def running(self) -> bool:
        """True between starting a pulse and its last turn."""
        return self._timer.isActive()

    def start(self) -> None:
        """Pulse from the beginning, replacing a pulse already under way."""
        self._left = TURNS
        self._show(True)
        self._timer.start()

    def stop(self) -> None:
        """Stop pulsing and leave the button exactly as it was."""
        self._timer.stop()
        self._left = 0
        self._show(False)

    def _turn(self) -> None:
        """One half of a pulse: lit becomes dark, dark becomes lit."""
        self._left -= 1
        if self._left <= 0:
            self.stop()
            return
        self._show(not self._lit)

    def _show(self, lit: bool) -> None:
        """Put the ring on or take it off, then have the style read it again."""
        self._lit = lit
        self._button.setProperty(PULSE_PROPERTY, PULSE_ON if lit else None)
        style = self._button.style()
        style.unpolish(self._button)
        style.polish(self._button)
        self._button.update()
