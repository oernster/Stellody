"""Dialogs: a first-stop base, the licence viewer and About."""

from __future__ import annotations

import math
import pathlib

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QAbstractScrollArea,
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from stellody.shared import resources
from stellody.shared.version import (
    APP_AUTHOR,
    APP_NAME,
    APP_TAGLINE,
    COPYRIGHT_NOTICE,
    __version__,
)
from stellody.ui.about_credits import (
    NO_SHOP_AFFILIATION,
    credits_html,
    sources_html,
)
from stellody.ui.auto_scroller import AutoScroller
from stellody.ui.bottom_tray import BOTTOM_ICON_PX
from stellody.ui.icons import plain_icon
from stellody.ui.widgets import ReadingPane

# Every picture a dialog control wears is drawn at the size the switches along
# the foot of the window use, read from there rather than stated again, so a
# picture in a dialog cannot drift from a picture in a tray.
CONTROL_ICON_PX = BOTTOM_ICON_PX
# The way out of a dialog, which is Oliver's artwork like the rest.
CLOSE_ICON = "close.png"

# The stylesheet rule that makes a label a heading. Named once here so the
# rule and every dialog asking for it cannot come to disagree.
DIALOG_TITLE_NAME = "DialogTitle"
ABOUT_ICON_PX = 96
ABOUT_MIN_WIDTH_PX = 560
ABOUT_BODY_MIN_HEIGHT_PX = 330
LICENCE_HEIGHT_PX = 520
# A licence arrives hard wrapped, so the dialog is fitted to the width its
# own wrapping asks for. Measured: the LGPL text wants 1009px at the setup
# program's monospace size, so the previous 900 cap cut 147px off the right
# of every line. The cap guards a pathological line rather than a real
# licence; the screen is the harder limit of the two.
LICENCE_MAX_WIDTH_PX = 1400

# Qt's Wayland platform plugins all carry this prefix: wayland, wayland-egl,
# wayland-brcm.
WAYLAND_PLATFORM_PREFIX = "wayland"

LICENCE_FALLBACK = (
    "The licence text could not be located beside the application. "
    "It is available in the source repository."
)


def makes_window_early(platform_name: str) -> bool:
    """Whether a dialog makes its native window before it is sized.

    Every platform but Wayland, where doing so corrupts the window behind it;
    see FirstStopDialog.
    """
    return not platform_name.startswith(WAYLAND_PLATFORM_PREFIX)


class FirstStopDialog(QDialog):
    """A dialog that opens already focused on its first usable control.

    The opposite of the main window on purpose. A window is looked at before
    it is acted in, so nothing there is lit until the first Tab; a dialog was
    opened deliberately, to do the one thing it is for, so making somebody
    press Tab before anything is focused costs a keystroke and tells them
    nothing. On a form it also puts the caret straight in the field the dialog
    exists to fill.

    A subclass that overrides `showEvent` must call `super()`; without it that
    dialog quietly goes back to opening on nothing.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        # The native window is made now, before any subclass sizes itself.
        # Measured on 2026-09-16 on a 3440 wide primary beside 13 inch panels
        # at 250% and 300%: a dialog sized before its window exists opens at
        # its width times the panel's scale whenever that product passes the
        # primary's width, so 1152 wide came up 3441 wide across every screen.
        # Made first, every size tried opened as asked.
        #
        # Never on Wayland. Measured on 2026-09-17 in the flatpak on a 200%
        # panel the compositor scales fractionally at 180%: a dialog window
        # made before it is shown sends the main window behind it through one
        # frame drawn at 1.8 but presented at 2.0, so the whole window shrank
        # to nine tenths inside a ghost of its own frame and a caret was left
        # blinking beside a button once the dialog closed. The same build with
        # this one call skipped showed neither.
        if makes_window_early(QApplication.platformName()):
            self.winId()
        self._started = False

    def first_stop(self) -> QWidget | None:
        """The control the first Tab press would have reached; None where
        there is not one.

        Walked along the toolkit's OWN focus chain rather than over the child
        list, so the answer is what Tab actually does rather than what the
        order of construction suggests. The chain is a cycle, hence the seen
        set; a dialog with nothing focusable answers None rather than failing.

        Anything disabled, hidden or refusing tab focus is passed over, so a
        dialog whose leading control is dead opens on the first live one.

        A reading pane is passed over as well, even though it is a genuine Tab
        stop while it overflows. Opening on one draws the ring round the whole
        page before anybody has done anything, which outlines everything while
        offering nothing to act on: the reason a dialog opens focused at all is
        to put somebody where they can act; a page they can only read is not
        that place. It keeps its stop, so a long guide is still readable
        from the keyboard; it is simply not what the dialog opens on. Where a
        pane is all there is, the dialog opens on nothing rather than on it.
        """
        widget, seen = self.nextInFocusChain(), set()
        while widget is not None and id(widget) not in seen:
            seen.add(id(widget))
            if (
                widget is not self
                and self.isAncestorOf(widget)
                and widget.isEnabled()
                and widget.isVisible()
                and not isinstance(widget, QAbstractScrollArea)
                and bool(widget.focusPolicy() & Qt.FocusPolicy.TabFocus)
            ):
                return widget
            widget = widget.nextInFocusChain()
        return None

    def showEvent(self, event) -> None:
        """Focus the first stop the first time the dialog opens."""
        super().showEvent(event)
        if self._started:
            return
        self._started = True
        stop = self.first_stop()
        if stop is not None:
            # The tab reason, so it wears the same ring a tabbed-to control
            # wears rather than a different-looking one.
            stop.setFocus(Qt.FocusReason.TabFocusReason)


def title_label(text: str, parent: QWidget) -> QLabel:
    """A dialog's own name, centred across the top of it.

    The title bar already carries the name, so this is not the only place it
    is said; it is the place it is READ. A dialog opened from a picture-only
    button arrives with nothing on its face saying what was just pressed;
    a title bar is a thin strip somebody is not looking at.

    A heading is not a control, so it takes no focus and the ring steps over
    it exactly as it steps over a separator.
    """
    label = QLabel(text, parent)
    label.setObjectName(DIALOG_TITLE_NAME)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return label


def wearing(button: QPushButton, artwork: pathlib.Path | None) -> QPushButton:
    """Put a dialog control's picture on it, at the shared size.

    Answers the button so this reads inline where one is built. A control
    whose picture is missing keeps its words rather than becoming a blank
    square, which is what an empty icon leaves it with.

    The size is read from the strip along the foot of the window rather than
    stated again here. Reported on 2026-09-08 against the first control to
    wear one: left to Qt's own default a picture arrives too small to notice.
    """
    button.setIcon(plain_icon(artwork))
    button.setIconSize(QSize(CONTROL_ICON_PX, CONTROL_ICON_PX))
    return button


def said_yes(parent: QWidget, title: str, text: str) -> bool:
    """Ask a yes or no question, No the default; whether somebody said yes.

    One home for the confirmation every destructive action asks for, so each
    asks it the same way with the same safe default.
    """
    answer = QMessageBox.question(
        parent,
        title,
        text,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return answer == QMessageBox.StandardButton.Yes


def close_row(dialog: QDialog) -> QHBoxLayout:
    """The shared trailing row holding a single Close button."""
    row = QHBoxLayout()
    row.addStretch()
    button = QPushButton("Close", dialog)
    button.setDefault(True)
    button.clicked.connect(dialog.accept)
    row.addWidget(button)
    return row


class LicenceDialog(FirstStopDialog):
    """Shows one licence text, sized to the text rather than to a guess."""

    def __init__(
        self,
        title: str,
        path: pathlib.Path | None,
        parent: QWidget | None = None,
        note: str = "",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        layout = QVBoxLayout(self)
        # A line of context above the text, where one is given: the setup
        # program says which program its licence covers and which it does not.
        self.note = QLabel(note, self)
        self.note.setWordWrap(True)
        self.note.setVisible(bool(note))
        layout.addWidget(self.note)
        self._body = QTextBrowser(self)
        self._body.setObjectName("LicenceView")
        # Measured 2026-08-28: a fresh widget carries the fallback proportional
        # font until the style is applied to it; the stylesheet only reaches it
        # on polish. Sizing the dialog before that measures the wrong font
        # entirely, so the licence opened 77px too narrow and lost the right of
        # every line the moment polish switched it to the monospace face.
        self._body.ensurePolished()
        self._body.setLineWrapMode(QTextBrowser.LineWrapMode.NoWrap)
        self._body.setPlainText(_licence_text(path))
        layout.addWidget(self._body)
        layout.addLayout(close_row(self))
        natural = self._natural_width()
        allowed = min(LICENCE_MAX_WIDTH_PX, _available_width(self))
        if natural > allowed:
            # The display cannot take the licence's own wrapping, so wrap it
            # here instead of letting every line run off the right edge.
            self._body.setLineWrapMode(QTextBrowser.LineWrapMode.WidgetWidth)
        self.resize(min(natural, allowed), LICENCE_HEIGHT_PX)
        self.scroller = AutoScroller(self._body)
        self.pane = ReadingPane(self._body)

    def _natural_width(self) -> int:
        """The width the licence's own hard wrapping asks for, plus the chrome."""
        document = math.ceil(self._body.document().idealWidth())
        scrollbar = self._body.verticalScrollBar().sizeHint().width()
        frame = 2 * self._body.frameWidth()
        margins = self.layout().contentsMargins()
        return document + scrollbar + frame + margins.left() + margins.right()


def _available_width(dialog: QDialog) -> int:
    """How wide the display will actually allow, so nothing opens off screen."""
    screen = dialog.screen() or QApplication.primaryScreen()
    if screen is None:
        return LICENCE_MAX_WIDTH_PX
    return screen.availableGeometry().width()


def _licence_text(path: pathlib.Path | None) -> str:
    """The licence file's text; an explanation when it is missing."""
    if path is None:
        return LICENCE_FALLBACK
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return LICENCE_FALLBACK


def about_html() -> str:
    """The whole body of the About dialog."""
    return (
        f"<h2>{APP_NAME}</h2>"
        f"<p><b>{APP_TAGLINE}</b></p>"
        f"<p><b>Version:</b> {__version__}</p>"
        f"<p><b>Author:</b> {APP_AUTHOR}</p>"
        f"<p>{COPYRIGHT_NOTICE}</p>"
        f"<p>{APP_NAME} is dual licensed: the model under GPL-3.0 and the user "
        "interface under LGPL-3.0. The packaged application as a whole is under "
        "GPL-3.0. The Help menu holds both licences and the third-party "
        "notices, which say where each library's source is.</p>"
        f"<p>{APP_NAME} reads your music folder and never writes to it. Every "
        "piece of state it keeps lives in its own store: your ratings, your "
        "play counts, the artwork it finds and every correction you accept in "
        "the repair screen. Repairing the library changes that store and never "
        "a music file, so a correction can always be taken straight back out "
        "and nothing you have collected is ever altered on disk.</p>"
        "<hr>"
        "<h3>Open source credits</h3>"
        f"<ul>{credits_html()}</ul>"
        "<p>Built on the Python and Qt ecosystems, with thanks to their "
        "communities.</p>"
        "<hr>"
        "<h3>Where the information comes from</h3>"
        f"<p>{APP_NAME} asks these public services when you look for music "
        "you do not hold, look for a cover or use Radio mode. It asks nothing "
        "of them otherwise. Nothing about you is sent: only the names of "
        "artists, albums and tracks; in Radio mode the country, filter and station you "
        "choose, with the identifiers they answered with.</p>"
        f"<ul>{sources_html()}</ul>"
        "<p>They are run at somebody else's expense and asked no faster than "
        "their terms allow. Please consider supporting them.</p>"
        "<hr>"
        "<h3>The shops</h3>"
        f"<p>{NO_SHOP_AFFILIATION}</p>"
    )


class AboutDialog(FirstStopDialog):
    """Identity, licensing and credits."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"About {APP_NAME}")
        self.setMinimumWidth(ABOUT_MIN_WIDTH_PX)
        layout = QVBoxLayout(self)
        badge = icon_label(self)
        if badge is not None:
            layout.addWidget(badge, alignment=Qt.AlignmentFlag.AlignHCenter)
        body = QTextBrowser(self)
        body.setOpenExternalLinks(True)
        body.setMinimumHeight(ABOUT_BODY_MIN_HEIGHT_PX)
        body.setHtml(about_html())
        layout.addWidget(body)
        layout.addLayout(close_row(self))
        self.scroller = AutoScroller(body)
        self.pane = ReadingPane(body)


def icon_label(parent: QWidget, size: int = ABOUT_ICON_PX) -> QLabel | None:
    """The application icon at a given size, when it resolves.

    Shared rather than copied, so a second dialog wanting the mark does not
    grow a second answer to where the file is and what to do when it is not
    there. The size is asked for, since how big the mark should be is the one
    part that belongs to the dialog showing it.
    """
    path = resources.window_icon_path()
    if path is None:
        return None
    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        return None
    label = QLabel(parent)
    label.setPixmap(
        pixmap.scaled(
            size,
            size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    )
    return label
