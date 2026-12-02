"""The three tray buttons that move between Player mode and Radio mode.

The way in and the way back share one place, the far left of the top tray,
so the modes toggle without the pointer moving (Oliver's ruling, RADIO.md
section 9 item 19): the radio in Player mode, the application's own mark in
Radio mode. The world button sits
directly right of that place and is there in Radio mode only.

Every picture names what a press would DO, as every switch in the application
does: the world wears the cross while the flags are shown, since that press
hides them, drawn by `struck_through` exactly as mute's is.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QPushButton, QWidget

from stellody.shared import resources
from stellody.ui.icons import plain_icon, struck_through
from stellody.ui.tray_metrics import ICON_PX, tray_button

# What each button is called where the menu bar offers it (FR-R43).
RADIO_MODE_LABEL = "&Radio mode"
PLAYER_MODE_LABEL = "&Player mode"
COUNTRIES_LABEL = "C&ountries"
RADIO_TOOLTIP = "Listen to internet radio"
PLAYER_TOOLTIP = "Back to your music"
SHOW_FLAGS_TOOLTIP = "Choose a country"
HIDE_FLAGS_TOOLTIP = "Hide the countries"


class ModeButtons:
    """Radio, the way back and the world, built on the tray that lays them out."""

    def __init__(
        self,
        parent: QWidget,
        enter_radio: Callable[[], None],
        leave_radio: Callable[[], None],
        toggle_flags: Callable[[], None],
    ) -> None:
        self.radio_button = tray_button(
            parent, resources.radio_mode_icon_path(), RADIO_TOOLTIP, enter_radio
        )
        self.player_button = tray_button(
            parent, resources.player_mode_icon_path(), PLAYER_TOOLTIP, leave_radio
        )
        self.world_button = tray_button(parent, None, "", toggle_flags)
        self.show_mode(radio=False)
        self.show_flags(showing=False)

    def stops(self) -> tuple[QPushButton, ...]:
        """All three, left to right as they are drawn; two are hidden at a time."""
        return (self.radio_button, self.player_button, self.world_button)

    def show_mode(self, radio: bool) -> None:
        """Offer the way out of the mode in force, plus the world in Radio mode."""
        self.radio_button.setVisible(not radio)
        self.player_button.setVisible(radio)
        self.world_button.setVisible(radio)

    def show_flags(self, showing: bool) -> None:
        """Say what a press of the world would do: show the flags, else hide them."""
        world = resources.world_icon_path()
        self.world_button.setIcon(
            struck_through(world, resources.negative_icon_path(), ICON_PX)
            if showing
            else plain_icon(world)
        )
        self.world_button.setToolTip(
            HIDE_FLAGS_TOOLTIP if showing else SHOW_FLAGS_TOOLTIP
        )
