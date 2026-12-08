"""Moving between Player mode and Radio mode (RADIO.md section 14).

The library and Radio mode's area are two pages of one stack, so leaving the
library touches nothing in it: the view, the highlight, the open album and
the search are exactly as they were when the listener comes back (FR-R39).
The window always opens in Player mode and the mode is never written down
(Oliver's ruling, item 17).

One audio chain plays one source at a time, so a switch stops whatever the
mode being left was playing (item 16).

What Radio mode hides is named once, in `_player_only` and
`_player_only_entries`, so a button and the menu entry standing for it cannot
come to disagree about whether they are there (FR-R41). Each is shown again
on the way back, except the search box, which comes back only if it was open.

Radio mode's area holds the flags and a country's stations, one at a time;
the stations are `radio_stations.py`'s. The sidebar of favourites and recent
plays stands at its left whichever is shown (`radio_favourites.py`).
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QHBoxLayout, QMenu, QStackedWidget, QWidget

from stellody.application.radio_service import RadioService
from stellody.ui import dialogs
from stellody.ui.flag_grid import FlagGrid
from stellody.ui.menus import menu_action
from stellody.ui.mode_buttons import (
    COUNTRIES_LABEL,
    PLAYER_MODE_LABEL,
    RADIO_MODE_LABEL,
)

# Radio mode hides discovery's bars and its stop, so a run is not left going
# out of sight: it is stopped first, if the listener agrees (item 34).
STOP_DISCOVERY_QUESTION = (
    "A discovery search is still running. Stop it and switch to Radio mode?"
)


@dataclass(frozen=True, slots=True)
class LeftBehind:
    """What the library's own controls held when Radio mode was entered.

    Its filter is not among them: the library keeps that itself; the
    button shows it again on the way back (FR-R68).
    """

    searching: bool = False


def _stack(parent: QWidget, *pages: QWidget) -> QStackedWidget:
    """Pages one at a time, in a holder that is never a stop itself."""
    stack = QStackedWidget(parent)
    stack.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    for page in pages:
        stack.addWidget(page)
    return stack


def _beside(parent: QWidget, sidebar: QWidget, area: QWidget) -> QWidget:
    """The sidebar at the left, the area taking the rest (items 26, 27)."""
    holder = QWidget(parent)
    row = QHBoxLayout(holder)
    row.setContentsMargins(0, 0, 0, 0)
    row.addWidget(sidebar)
    row.addWidget(area, stretch=1)
    return holder


class RadioMode:
    """The window's half of moving between the library and the radio."""

    def start_radio_mode(self, library: QWidget, radio: RadioService | None) -> QWidget:
        """Put the library beside Radio mode's area; give back the holder.

        A window given no radio still switches mode; it simply has no station
        to find or stop, which is what every test about something else wants.
        """
        self._radio = radio
        self._in_radio = False
        self._left_behind = LeftBehind()
        self.start_radio_filtering()
        self._flags = FlagGrid(self)
        self._stations_page = self.start_radio_stations()
        self._radio_area = _stack(
            self, self._stations_page, self._flags, self.start_radio_listening()
        )
        self._radio_page = _beside(
            self, self.start_radio_favourites(), self._radio_area
        )
        self._library_page = library
        self._mode_area = _stack(self, library, self._radio_page)
        # Every way a page changes, so no route past the rule is left over.
        self._radio_area.currentChanged.connect(self.follow_sizing)
        self._mode_area.currentChanged.connect(self.follow_sizing)
        return self._mode_area

    @property
    def radio_mode(self) -> bool:
        """True while Radio mode is in force."""
        return self._in_radio

    @property
    def showing_flags(self) -> bool:
        """True while Radio mode's area is showing the flags."""
        return self._radio_area.currentWidget() is self._flags

    def _mirror_mode(self, view_menu: QMenu) -> None:
        """The three mode buttons on the View menu, each shown where it is."""
        self._radio_action = menu_action(
            view_menu, self, RADIO_MODE_LABEL, self.enter_radio
        )
        self._player_action = menu_action(
            view_menu, self, PLAYER_MODE_LABEL, self.leave_radio
        )
        self._countries_action = menu_action(
            view_menu, self, COUNTRIES_LABEL, self.toggle_flags, checkable=True
        )
        for action in self._radio_only_entries():
            action.setVisible(False)

    @Slot()
    def enter_radio(self) -> None:
        """Stop the library, put the flags up and wear Radio mode's tray.

        A discovery search still running is stopped first if the listener
        says so; otherwise Player mode stays, the search with it (FR-R71).
        """
        if not self._discovery_let_go():
            return
        self.stop_playback()
        self.quiet_hidden()
        self._left_behind = LeftBehind(searching=self._tray.searching)
        self._in_radio = True
        self._mode_area.setCurrentWidget(self._radio_page)
        self._show_furniture()
        self.show_flags(True)
        self.show_sidebar()
        self._show_transport()
        # A flat line and no play count at once rather than at the next poll
        # (FR-R76): the library's highlight is still there, out of sight.
        self.follow_shape()
        self.follow_plays()

    def _discovery_let_go(self) -> bool:
        """Whether no discovery search stands in the way, asking if one does.

        No is the default, since a stop throws the run's answer away.
        """
        if not self._discovery_runner.running:
            return True
        if not dialogs.said_yes(self, RADIO_MODE_LABEL, STOP_DISCOVERY_QUESTION):
            return False
        self.stop_discovery()
        return True

    @Slot()
    def leave_radio(self) -> None:
        """Stop the station and go back to the library as it was left."""
        self.stop_station()
        # The station's stream is closed, so the device can be asked again.
        self.device_changed()
        self._in_radio = False
        self._mode_area.setCurrentWidget(self._library_page)
        self._show_furniture()
        self._show_transport()
        self.follow_shape()
        self.follow_plays()

    @Slot()
    def toggle_flags(self) -> None:
        """Show the flags; hide them when they are already shown."""
        self.show_flags(not self.showing_flags)

    def show_flags(self, showing: bool) -> None:
        """Put the flags up or take them down; say so on the button and menu.

        The globe and its menu entry stay disabled until a country has been
        chosen: before then, putting the flags away would show nothing
        (item 37, FR-R74).
        """
        self._radio_area.setCurrentWidget(
            self._flags if showing else self._stations_page
        )
        self._tray.modes.show_flags(showing)
        self._countries_action.setChecked(showing)
        chosen = self._country is not None
        self._tray.modes.world_button.setEnabled(chosen)
        self._countries_action.setEnabled(chosen)

    def stop_station(self) -> None:
        """Disconnect the station in hand; hold one still connecting (FR-R57).

        The play in progress is closed with how long it lasted (FR-R64).
        """
        self.hold_station()
        self.end_play_record()
        if self._radio is not None:
            self._radio.player.stop()
        self.put_station_view_away()

    def pausable(self, playing: bool) -> bool:
        """Whether the play button may offer Pause: never in Radio mode.

        A station cannot be paused, while the library and the radio share one
        engine, so the library's transport reads playing whenever a station is
        heard; Radio mode holds the button at Play, locked out (FR-R46).
        """
        return playing and not self._in_radio

    def offer_transport(self, loaded: bool, playing: bool, can_start: bool) -> None:
        """Offer what the mode in force can do: the library's, else the radio's.

        Radio mode offers Stop while a station is connected and Play while one
        is in hand and not (FR-R46); Previous and Next are hidden there.
        """
        if not self._in_radio:
            self._tray.set_transport_enabled(loaded, playing, can_start)
            return
        live = self.radio_live()
        held = self.station_in_hand() is not None
        self._tray.set_transport_enabled(
            loaded=False, playing=live, can_start=held and not live
        )

    def _show_furniture(self) -> None:
        """Show what the mode in force offers; hide what it does not."""
        radio = self._in_radio
        tray = self._tray
        for widget in self._player_only():
            widget.setVisible(not radio)
        for action in self._player_only_entries():
            action.setVisible(not radio)
        for action in self._radio_only_entries():
            action.setVisible(radio)
        tray.modes.show_mode(radio)
        # The box comes back only if it was open: a box shown afresh would
        # offer a search nobody asked for.
        tray.search_box.setVisible(not radio and self._left_behind.searching)
        # Filter narrows what the mode shows: the stations here, the library
        # there, each keeping its own filter for the return (FR-R68).
        self.show_filter_for_mode(radio)
        # The library is not on show, so what orders or opens it is not
        # offered (FR-R42); back in Player mode the view decides as before.
        self._descending_action.setEnabled(not radio)
        self.show_nesting_actions(not radio and not self.showing_covers)

    def _player_only(self) -> tuple[QWidget, ...]:
        """Every widget Radio mode hides, the rules left with nothing included."""
        tray, strip = self._tray, self._bottom_tray
        return (
            strip.choose_button,
            tray.search_button,
            tray.previous_button,
            tray.next_button,
            tray.discovery_bar,
            tray.discover_button,
            tray.unanswered_button,
            tray.library_separator,
            strip.rescan_button,
            strip.repair_button,
            strip.showing_separator,
            strip.showing.view_button,
            strip.sound.exclusive_button,
            strip.sound_separator,
            *strip.switch_stops(),
        )

    def _player_only_entries(self) -> tuple[QAction, ...]:
        """The menu entries standing for what Radio mode hides."""
        return (
            self._radio_action,
            self._choose_action,
            self._rescan_action,
            self._repair_action,
            self._discover_action,
            self._unanswered_action,
            self._search_action,
            self._covers_action,
            self._list_action,
            self._exclusive_action,
            self._shuffle_action,
            self._repeat_menu.menuAction(),
            self._previous_action,
            self._next_action,
        )

    def _radio_only_entries(self) -> tuple[QAction, ...]:
        """The menu entries Radio mode alone offers."""
        return (self._player_action, self._countries_action, *self._own_actions)
