"""The station playing, as Radio mode shows it (RADIO.md section 18).

A live stream has no length, so the position bar says how long the station has
been heard rather than where it has reached (FR-R78). While a station plays its
view fills the radio area (FR-R79); the view remembers what it replaced, so a
Stop puts back the flags or the stations the listener was looking at. The
globe still goes to the flags; the foot's line and Go to playing bring the
view back, as they bring back the album playing in Player mode.

**The keyboard is never left on the view.** It holds no control, so a page
hidden under the keyboard would leave it on a container where Space does
nothing (measured: Qt handed the focus to the view itself). It goes to Stop,
where Space stops the station, then back to the page Stop shows again.
"""

from __future__ import annotations

from PySide6.QtCore import Slot
from PySide6.QtWidgets import QWidget

from stellody.domain.playback import PlaybackPosition
from stellody.ui.links import open_externally
from stellody.ui.now_playing import GO_TO_PLAYING_LABEL
from stellody.ui.settings_keys import UNPLAYABLE_MESSAGE_MS
from stellody.ui.station_view import STATION_VIEW_PX, StationView
from stellody.ui.station_words import station_details

GO_TO_STATION_LABEL = "Go to &playing station"
HOMEPAGE_REFUSED = "The browser would not open {address}"


class RadioListening:
    """The window's half of showing the station playing."""

    def start_radio_listening(self) -> StationView:
        """Build the station view; the radio area holds it as a page."""
        self._station_view = StationView(self, self._open_homepage)
        self._before_view: QWidget | None = None
        return self._station_view

    @property
    def showing_station(self) -> bool:
        """True while the radio area shows the station playing."""
        return self._radio_area.currentWidget() is self._station_view

    def follow_sizing(self) -> None:
        """Hold the size button while the station playing fills the area.

        Asked of the mode as well as the page: the radio area keeps its page
        behind Player mode, where the sleeves are sized as ever.
        """
        self._bottom_tray.showing.set_sizing_held(
            self.radio_mode and self.showing_station
        )

    def show_place(self, position: PlaybackPosition | None) -> None:
        """The library's place along the groove; the radio's time heard."""
        if self.radio_mode:
            self._position_bar.show_listened(position)
        else:
            self._position_bar.show_position(position)

    def _playing_station(self):
        """The station the player holds; None while there is none."""
        if self._radio is None:
            return None
        return self._radio.player.station

    def show_station_view(self) -> None:
        """Fill the radio area with the station playing (FR-R79).

        The globe is offered whatever was chosen before, since it is the way
        from here to the flags.
        """
        if self._playing_station() is None:
            return
        if not self.showing_station:
            held = self._keyboard_in_area()
            self._before_view = self._radio_area.currentWidget()
            self._radio_area.setCurrentWidget(self._station_view)
            if held:
                self._tray.stop_button.setFocus()
        self._tray.modes.show_flags(False)
        self._countries_action.setChecked(False)
        self._tray.modes.world_button.setEnabled(True)
        self._countries_action.setEnabled(True)
        self.refresh_station_view()

    def put_station_view_away(self) -> None:
        """Show again what the station view replaced: the stations, else the flags."""
        if not self.showing_station:
            return
        held = self._keyboard_in_area() or self._tray.stop_button.hasFocus()
        self.show_flags(self._before_view is not self._stations_page)
        if held:
            self._radio_area.currentWidget().setFocus()

    def _keyboard_in_area(self) -> bool:
        """Whether the window's keyboard is on something in the radio area.

        Asked of the window rather than the application, since a window shown
        without being activated has no application focus widget at all.
        """
        focus = self.focusWidget()
        return focus is not None and self._radio_area.isAncestorOf(focus)

    def refresh_station_view(self) -> None:
        """Draw the station playing as it now stands: its picture and its words."""
        station = self._playing_station()
        if station is None or not self.showing_station:
            return
        if not self._station_pictures.holds(station.uuid):
            self.want_logos((station,))
        picture = self._station_pictures.icon(station, STATION_VIEW_PX)
        said = self._radio.player.status().now_playing
        self._station_view.show_details(
            station_details(station, said), picture.pixmap(STATION_VIEW_PX)
        )

    def follow_station_view(self) -> None:
        """Name Go to playing for the mode; in Radio mode, keep the view current."""
        action = self.go_to_playing_action
        action.setText(GO_TO_STATION_LABEL if self.radio_mode else GO_TO_PLAYING_LABEL)
        if not self.radio_mode:
            return
        action.setEnabled(self._playing_station() is not None and self.radio_live())
        self.refresh_station_view()

    @Slot()
    def go_to_playing_station(self) -> None:
        """Bring the station view back while a station plays."""
        if self.radio_live():
            self.show_station_view()

    def _open_homepage(self, address: str) -> None:
        """Hand the station's homepage to the browser; say so if it declines."""
        if not open_externally(address):
            self.statusBar().showMessage(
                HOMEPAGE_REFUSED.format(address=address), UNPLAYABLE_MESSAGE_MS
            )
