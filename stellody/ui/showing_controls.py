"""The two controls saying what the library is shown as.

They sit together on the bottom strip because both change what is on show
rather than what is playing: what the library is drawn as and how large the
sleeves are. The equalizer used to follow them; it shapes what is heard rather
than what is shown, so it now sits with the volume in `sound_controls.py`.

Every picture here names what a press would DO rather than what is the case, so
the view toggle shows the view it would move to and the size button the size it
would move to. A button naming what is already on show reads as a label rather
than as something to press.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from stellody.shared import resources
from stellody.ui.covering import CoverSize
from stellody.ui.tray_parts import icon_button

COVERS_TOOLTIP = "Switch to album art"
LIST_TOOLTIP = "Switch to the list"
# One picture per size, named against the size itself rather than by position,
# so adding a fourth size cannot silently shift the other three.
SIZE_ICONS = {
    CoverSize.MEDIUM: resources.medium_grid_icon_path,
    CoverSize.LARGE: resources.large_grid_icon_path,
    CoverSize.EXTRA_LARGE: resources.extra_large_grid_icon_path,
}
SIZE_NAMES = {
    CoverSize.MEDIUM: "medium",
    CoverSize.LARGE: "large",
    CoverSize.EXTRA_LARGE: "extra large",
}


class ShowingControls(QWidget):
    """The view toggle, then the sleeve size."""

    def __init__(
        self,
        parent: QWidget,
        button_px: int,
        icon_px: int,
        gap_px: int,
        toggle_view: Callable[[], None] = lambda: None,
        toggle_cover_size: Callable[[], None] = lambda: None,
    ) -> None:
        super().__init__(parent)
        # A container is never a stop, so it is said rather than assumed.
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        # Two reasons the size button can have nothing to size; it is live
        # only while neither holds (`_follow`).
        self._covers = False
        self._held = False
        self.view_button = icon_button(
            self,
            resources.view_icon_path(),
            COVERS_TOOLTIP,
            toggle_view,
            button_px,
            icon_px,
        )
        self.size_button = icon_button(
            self, None, "", toggle_cover_size, button_px, icon_px
        )
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(gap_px)
        row.addWidget(self.view_button)
        row.addWidget(self.size_button)

    def stops(self) -> tuple[QPushButton, ...]:
        """These controls, left to right as they are drawn."""
        return (self.view_button, self.size_button)

    def set_showing_covers(self, covers: bool) -> None:
        """Say what pressing the view toggle would do from here.

        The size button means nothing over the list, so it is disabled there
        rather than left to do nothing: a dead stop is skipped by the ring and
        shows no border, which is how this application says not now.
        """
        self.view_button.setToolTip(LIST_TOOLTIP if covers else COVERS_TOOLTIP)
        self._covers = covers
        self._follow()

    def set_sizing_held(self, held: bool) -> None:
        """Hold the size button while one station fills Radio mode's area.

        There is nothing there to size: the station is drawn at one size of
        its own (RADIO.md FR-R82).
        """
        self._held = held
        self._follow()

    def _follow(self) -> None:
        """Live over sleeves, flags or stations; otherwise not now."""
        self.size_button.setEnabled(self._covers and not self._held)

    def set_next_cover_size(self, size: CoverSize) -> None:
        """Show the size a press would move to; say it in the tooltip too."""
        self.size_button.setIcon(QIcon(str(SIZE_ICONS[size]())))
        self.size_button.setToolTip(f"Show {SIZE_NAMES[size]} album art")
