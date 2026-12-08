"""An amber ring pulsed round a tray button, then taken away.

The turns are driven by hand rather than waited for, so the tests say how
many there are without depending on a clock.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from stellody.ui.button_pulse import PULSE_ON, PULSE_PROPERTY, PULSES, ButtonPulse
from stellody.ui.flashing import TURNS_PER_PULSE
from stellody.ui.theme import Mode, stylesheet
from stellody.ui.tray_metrics import BUTTON_PX


@pytest.fixture
def button(application: QApplication):
    """A tray button wearing the application's own stylesheet."""
    application.setStyleSheet(stylesheet(Mode.DARK))
    holder = QWidget()
    made = QPushButton(holder)
    made.setObjectName("TrayButton")
    made.setFixedSize(BUTTON_PX, BUTTON_PX)
    holder.show()
    application.processEvents()
    yield made
    holder.close()


def _lit(button: QPushButton) -> bool:
    return button.property(PULSE_PROPERTY) == PULSE_ON


class TestThePulse:
    def test_it_is_dark_to_begin_with(self, button) -> None:
        pulse = ButtonPulse(button)
        assert not pulse.running
        assert not _lit(button)

    def test_starting_lights_the_ring(self, button) -> None:
        pulse = ButtonPulse(button)
        pulse.start()
        assert pulse.running
        assert _lit(button)

    def test_it_pulses_three_times_then_stops(self, button) -> None:
        """Three, as Oliver asked on 2026-12-08: once more than the row flash,
        since this one is pointing at a cause rather than at a result."""
        assert PULSES == 3
        pulse = ButtonPulse(button)
        pulse.start()
        lit = []
        while pulse.running:
            lit.append(_lit(button))
            pulse._turn()
        assert lit.count(True) == PULSES
        assert len(lit) == PULSES * TURNS_PER_PULSE
        assert not _lit(button)

    def test_stopping_leaves_the_button_as_it_was(self, button) -> None:
        pulse = ButtonPulse(button)
        pulse.start()
        pulse.stop()
        assert not pulse.running
        assert not _lit(button)

    def test_the_ring_is_drawn(self, application, button) -> None:
        """The property alone proves nothing; the stylesheet has to answer it."""
        dark = button.grab().toImage()
        pulse = ButtonPulse(button)
        pulse.start()
        application.processEvents()
        assert button.grab().toImage() != dark, "nothing on screen pulsed"
        pulse.stop()
        application.processEvents()
        assert button.grab().toImage() == dark, "the ring outlived the pulse"

    def test_it_shows_over_the_keyboard_ring(self, application, button) -> None:
        """Focus shares its rule with hover, so this is also the button the
        pointer is resting on: the amber has to win the tie, not lose it."""
        button.setFocus()
        application.processEvents()
        green = button.grab().toImage()
        pulse = ButtonPulse(button)
        pulse.start()
        application.processEvents()
        assert button.grab().toImage() != green, "the green ring hid the pulse"
