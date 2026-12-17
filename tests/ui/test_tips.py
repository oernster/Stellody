"""A button says what it is almost as soon as somebody looks at it.

Qt holds a tooltip back for the better part of a second, which on a strip of
picture buttons means guessing at what each one does. The wait is a style hint
rather than a setting, so the only way to shorten it is a style that answers
that one question differently and every other question as before.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QPushButton,
    QStyle,
    QStyleFactory,
    QToolTip,
    QWidget,
)
from results_support import waited_for

from stellody.launch import configure
from stellody.ui.theme import Mode, stylesheet
from stellody.ui.tips import WAKE_UP_MS, QuickTips, show_tips_quickly

WAKE_UP = QStyle.StyleHint.SH_ToolTip_WakeUpDelay
FALL_ASLEEP = QStyle.StyleHint.SH_ToolTip_FallAsleepDelay
ALWAYS = Qt.WidgetAttribute.WA_AlwaysShowToolTips
# Long enough for the wake-up delay many times over, so a tip that does not
# appear within it is one that was never going to.
TIP_WAIT_MS = WAKE_UP_MS * 10


class _RememberingApplication:
    """Stands in for the application, to keep the real one's style alone.

    It answers everything the start of a launch asks of an application, so
    that the one call this is about can be watched for without a second real
    QApplication being made to hold a style nobody wants afterwards.
    """

    def __init__(self, style: QStyle) -> None:
        self._style = style
        self.given: QStyle | None = None
        self.display_name_asked_for: str | None = None

    def style(self) -> QStyle:
        return self._style

    def setStyle(self, style: QStyle) -> None:
        self.given = style

    def setApplicationName(self, name: str) -> None:
        """Absorbed: identity is not what this is about."""

    def setApplicationDisplayName(self, name: str) -> None:
        """Recorded rather than absorbed; asking for one is the defect."""
        self.display_name_asked_for = name

    def setApplicationVersion(self, version: str) -> None:
        """Absorbed."""

    def setOrganizationName(self, name: str) -> None:
        """Absorbed."""

    def setQuitOnLastWindowClosed(self, quit_on_close: bool) -> None:
        """Absorbed."""

    def setWindowIcon(self, icon: object) -> None:
        """Absorbed."""


def _base() -> QStyle:
    """A real style to sit underneath, built fresh so nothing is shared."""
    return QStyleFactory.create(QStyleFactory.keys()[0])


def _quick() -> QuickTips:
    """The style under test, over a base of its own."""
    return QuickTips(_base().name())


class TestTheWait:
    def test_a_tip_waits_barely_at_all(self, application: QApplication) -> None:
        assert _quick().styleHint(WAKE_UP) == WAKE_UP_MS

    def test_that_is_far_less_than_qt_would_wait(
        self, application: QApplication
    ) -> None:
        """The point of it, stated against the wait it replaces."""
        base = _base()
        assert WAKE_UP_MS < base.styleHint(WAKE_UP)

    def test_every_other_question_is_answered_as_before(
        self, application: QApplication
    ) -> None:
        """Only the one hint moves, so nothing about the drawing changes."""
        base = _base()
        quick = _quick()
        for hint in (FALL_ASLEEP, QStyle.StyleHint.SH_ToolTip_Mask):
            assert quick.styleHint(hint) == base.styleHint(hint)


class TestPuttingItInFront:
    def test_the_application_is_given_the_quicker_style(
        self, application: QApplication
    ) -> None:
        standing_in = _RememberingApplication(_base())
        show_tips_quickly(standing_in)
        assert isinstance(standing_in.given, QuickTips)

    def test_it_keeps_the_style_that_was_there_underneath(
        self, application: QApplication
    ) -> None:
        """A proxy answers from the style underneath it, so that has to be
        the one already in use rather than whatever the default happens to
        be. It is named rather than handed over, since the application
        destroys the style it replaces.
        """
        was = _base()
        standing_in = _RememberingApplication(was)
        show_tips_quickly(standing_in)
        assert standing_in.given.baseStyle().name() == was.name()


@pytest.fixture
def quick_application(application: QApplication) -> Iterator[QApplication]:
    """The application as a launch leaves it: quick tips under the theme.

    The session's own style and stylesheet are put back afterwards, so no
    other test inherits them.
    """
    was_style = application.style().name()
    was_sheet = application.styleSheet()
    show_tips_quickly(application)
    application.setStyleSheet(stylesheet(Mode.DARK))
    yield application
    QToolTip.hideText()
    application.setStyleSheet(was_sheet)
    application.setStyle(QStyleFactory.create(was_style))


def _hovered_while_another_window_is_active(holder: QWidget) -> QWidget:
    """Show `holder` with a button, activate another window, hover the button.

    The other window is handed back so the caller holds it: collected, it
    would close and hand focus back, passing the test for the wrong reason.
    """
    button = QPushButton("tip", holder)
    button.setToolTip("Says what it does")
    holder.show()
    holder.activateWindow()
    other = QWidget()
    other.show()
    other.activateWindow()
    waited_for(None, lambda: not holder.isActiveWindow(), TIP_WAIT_MS)
    assert not holder.isActiveWindow()
    # A hover with a button held is a drag, which Qt never gives a tip; one
    # left pressed by an earlier test in the worker failed this in the gate.
    held = QGuiApplication.mouseButtons()
    assert held == Qt.MouseButton.NoButton, "an earlier test left a button held"
    QTest.mouseMove(button, QPoint(1, 1))
    QTest.mouseMove(button, QPoint(2, 2))
    return other


class TestWhateverHasFocus:
    """Reported by Oliver on 2026-09-18, on the installed 1.7.0 build.

    Tooltips came and went. Qt shows one only while its window is the active
    window unless that window says otherwise, so hovering Stellody while
    another application held focus showed nothing. Reproduced offscreen the
    same day: no tip over an inactive window, a tip once it carries
    `WA_AlwaysShowToolTips`.
    """

    def test_an_inactive_window_still_shows_its_tip(
        self, quick_application: QApplication
    ) -> None:
        holder = QWidget()
        other = _hovered_while_another_window_is_active(holder)

        assert waited_for(quick_application, QToolTip.isVisible, TIP_WAIT_MS)
        assert other.isActiveWindow()

    def test_a_dialog_is_given_the_same(self, quick_application: QApplication) -> None:
        """Every window, not only the main one: a dialog is a window too."""
        owner = QWidget()
        dialog = QDialog(owner)
        dialog.show()

        assert dialog.testAttribute(ALWAYS)

    def test_a_widget_inside_a_window_is_left_alone(
        self, quick_application: QApplication
    ) -> None:
        """Qt reads the attribute from the window, so a child needs none."""
        holder = QWidget()
        button = QPushButton("tip", holder)
        holder.show()

        assert not button.testAttribute(ALWAYS)


class TestAtStartup:
    def test_the_launch_asks_for_them(self, application: QApplication) -> None:
        """Where it is asked for, since a style nobody installs changes nothing."""
        standing_in = _RememberingApplication(_base())
        configure(standing_in)
        assert isinstance(standing_in.given, QuickTips)

    def test_no_display_name_is_ever_asked_for(self) -> None:
        """Reported by Oliver on 2026-09-09, seen on Linux and nowhere else.

        Qt's Linux platform plugins join a window title to the application's
        display name with an EM DASH, in `formatWindowTitle`. Setting a display
        name therefore put a banned character into the results screen's title
        bar without any source file here containing one; no search of this tree
        could have found it. Not setting one is the whole fix, so this
        holds the composition root to it.
        """
        standing_in = _RememberingApplication(_base())
        configure(standing_in)
        assert standing_in.display_name_asked_for is None
