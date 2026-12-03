"""The window's half of the sidebar: favourites and what was played (section 16).

Everything here reads or writes the library (`RadioLibrary`), which borrows
the window's own database connection, so all of it runs on the interface
thread; none of it waits on the network. Logos are the exception, fetched by
the same errand the grid's are (`radio_stations.py`).

After every change the sidebar is drawn again from the library whole, so what
it shows cannot drift from what is kept.

**A play is recorded as it starts and closed as it ends** (FR-R64). Starting
puts the station first among the recently played at once; its length is kept
when it is stopped, replaced or the application quits. A station that falls
silent by itself is counted until one of those happens.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPoint, QTimer, Slot
from PySide6.QtWidgets import QAbstractItemView, QMenu

from stellody.domain.radio import Station
from stellody.domain.radio_library import Played
from stellody.ui.lift_menu import emptied
from stellody.ui.station_model import station_of
from stellody.ui.station_sidebar import StationSidebar

ADD_FAVOURITE = "Add to favourites"
REMOVE_FAVOURITE = "Remove from favourites"
RENAME = "Rename"
REMOVE = "Remove"
# Every station's menu leads with what a press of Play or Stop would do to it
# (Oliver's ruling, RADIO.md item 39).
PLAY_STATION = "Play"
STOP_STATION = "Stop"

# A line of a station's right-click menu: its words and what it does.
MenuLine = tuple[str, Callable[[], None]]


class RadioFavourites:
    """Favourites and recently played, kept and shown."""

    def start_radio_favourites(self) -> StationSidebar:
        """Build the sidebar and wire its lists and the grid's menu to it."""
        self._sidebar = StationSidebar(self._station_pictures, self)
        self._station_menu = QMenu(self)
        self._playing_since: Played | None = None
        favourites = self._sidebar.favourites
        for view in self._station_views():
            view.customContextMenuRequested.connect(
                lambda point, view=view: self._raise_station_menu(view, point)
            )
            view.selectionModel().selectionChanged.connect(
                lambda chosen, _let_go, view=view: self._one_in_hand(view, chosen)
            )
        for listing in self._sidebar.lists():
            listing.activated.connect(self._station_chosen)
        favourites.dropped.connect(self._dropped)
        favourites.renamed.connect(self._renamed)
        return self._sidebar

    def _station_views(self) -> tuple[QAbstractItemView, ...]:
        """Every view a station is chosen in: the grid, then both sections."""
        return (self._stations, *self._sidebar.lists())

    def _one_in_hand(self, chosen_in: QAbstractItemView, chosen) -> None:
        """One station wears the ring: choosing in one view lets the rest go.

        Otherwise the grid and both sections could each keep one ringed; the
        ring would no longer say which one Play starts (item 38).
        """
        if chosen.isEmpty():
            return
        for view in self._station_views():
            if view is not chosen_in:
                view.clearSelection()

    def show_sidebar(self) -> None:
        """Draw both sections from the library; fetch the logos not held."""
        if self._radio is None:
            return
        library = self._radio.library
        self._sidebar.show_stations(
            tuple((f.station, f.name) for f in library.favourites()),
            library.recent_stations(),
        )
        self.want_logos(self._sidebar.stations())

    def sidebar_station(self) -> Station | None:
        """The station highlighted in the section that has the keyboard."""
        focused = self.focusWidget()
        for listing in self._sidebar.lists():
            if focused is listing:
                return listing.current_station()
        return None

    def begin_play_record(self, station: Station) -> None:
        """Keep a play of `station` starting now; show it first among recent."""
        self._playing_since = self._radio.library.begin_play(station)
        self.show_sidebar()

    def end_play_record(self) -> None:
        """Keep how long the play in progress lasted; nothing when none is."""
        started = self._playing_since
        if started is None:
            return
        self._playing_since = None
        self._radio.library.end_play(started)

    def _raise_station_menu(self, view: QAbstractItemView, point: QPoint) -> None:
        """Offer what can be done with the station under `point`.

        The favourites also offer adding a station by address and M3U, on a
        station or off one (item 44); the other lists offer nothing off one.
        """
        station = station_of(view.indexAt(point))
        is_favourites = view is self._sidebar.favourites
        if station is None and not is_favourites:
            return
        emptied(self._station_menu)
        if station is not None:
            self._add_lines(self._menu_lines(view, station))
        if is_favourites:
            if station is not None:
                self._station_menu.addSeparator()
            self._add_lines(self.own_station_lines())
        self._station_menu.popup(view.viewport().mapToGlobal(point))

    def _add_lines(self, lines: tuple[MenuLine, ...]) -> None:
        """Put each line in the station menu, wired to what it does."""
        for words, act in lines:
            line = self._station_menu.addAction(words)
            line.triggered.connect(lambda _checked=False, act=act: act())

    def _menu_lines(
        self, view: QAbstractItemView, station: Station
    ) -> tuple[MenuLine, ...]:
        """Play or Stop first (FR-R75); then a favourite renames and removes,
        any other is kept or let go (FR-R60)."""
        uuid = station.uuid
        favourites = self._sidebar.favourites
        first = (self._play_or_stop(station),)
        if view is favourites:
            return first + (
                (RENAME, lambda: favourites.rename(uuid)),
                (REMOVE, lambda: self._forget(uuid)),
            )
        if self._radio.library.is_favourite(uuid):
            return first + ((REMOVE_FAVOURITE, lambda: self._forget(uuid)),)
        return first + ((ADD_FAVOURITE, lambda: self._keep(station)),)

    def _play_or_stop(self, station: Station) -> MenuLine:
        """Stop for the station connecting or playing; Play for any other."""
        held = self._connecting
        if held is None and self.radio_live():
            held = self._radio.player.station
        in_play = held is not None and held.uuid == station.uuid
        if in_play:
            return (STOP_STATION, self.stop_playback)
        return (PLAY_STATION, lambda: self.play_station(station))

    def _keep(self, station: Station) -> None:
        """Keep a station as a favourite, last in order."""
        self._radio.library.add_favourite(station)
        self.show_sidebar()

    def _forget(self, uuid: str) -> None:
        """Let a favourite go; one of the listener's own is forgotten with it,
        since the favourites are the only place it could be reached (item 44)."""
        self._radio.library.remove_favourite(uuid)
        self._radio.library.remove_custom(uuid)
        self.show_sidebar()

    @Slot(str, int)
    def _dropped(self, uuid: str, row: int) -> None:
        """Keep a dropped station as a favourite where it landed (FR-R61)."""
        shown = (*self._sidebar.stations(), *self._stations.stations())
        station = next((s for s in shown if s.uuid == uuid), None)
        if station is None:
            return
        self._radio.library.place_favourite(station, row)
        self.show_sidebar()

    @Slot(str, str)
    def _renamed(self, uuid: str, name: str) -> None:
        """Keep the name typed; drawn again once the editor has closed."""
        self._radio.library.rename_favourite(uuid, name)
        QTimer.singleShot(0, self.show_sidebar)
