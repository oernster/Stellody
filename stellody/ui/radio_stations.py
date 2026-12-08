"""A country's stations: finding them, drawing them, playing one (section 15).

Everything here that waits on the network goes through an `ErrandRunner`, one
errand at a time for each kind: a search, a logo, a station starting. None of
them ever runs on the interface thread, which is where the window and the
sound are fed.

**The country chosen last wins** (FR-R52). A search cannot be called back once
asked, so a second country chosen meanwhile is remembered as the one wanted;
when the first answer lands it is dropped and the wanted one asked for.

**A stop while connecting holds** (FR-R57). Starting a station waits until it
has sound, so a Stop pressed meanwhile has nothing to stop yet. It is
remembered; the station is let go the moment it connects.
"""

from __future__ import annotations

from collections import deque

from PySide6.QtCore import QModelIndex, Slot

from stellody.domain.radio import PAGE_SIZE, Station, StationQuery
from stellody.domain.radio_countries import Country
from stellody.domain.streaming import StreamState
from stellody.ui.covering import CoverSize
from stellody.ui.errand_worker import ErrandRunner
from stellody.ui.radio_words import LOOKING, UNREACHABLE, none_found, station_line
from stellody.ui.settings_keys import STATUS_TIMEOUT_MS, UNPLAYABLE_MESSAGE_MS
from stellody.ui.station_grid import StationGrid
from stellody.ui.station_model import StationPictures
from stellody.ui.theme import Mode, palette_for

LOGO_FAILED = "a station logo could not be read: {error}"
DEVICE_WENT_MESSAGE = (
    "The sound output went, so the station stopped. Press play to listen again."
)


class RadioStations:
    """The window's half of a country's stations."""

    def start_radio_stations(self) -> StationGrid:
        """Build the station grid and the three errands it is fed by."""
        self._station_pictures = StationPictures()
        if self._radio is not None:
            self._station_pictures.offline = self._radio.library.may_be_offline
        self._stations = StationGrid(self._station_pictures, self)
        self._stations.activated.connect(self._station_chosen)
        self._stations.reached_end.connect(self._more_stations)
        # A single click chooses a flag, as one opens a sleeve; Enter and a
        # double click arrive as `activated` (FR-R50).
        self._flags.clicked.connect(self._country_chosen)
        self._flags.activated.connect(self._country_chosen)
        self._searching = ErrandRunner(self)
        self._fetching_logo = ErrandRunner(self)
        self._starting = ErrandRunner(self)
        self._country: Country | None = None
        self._wanted_query: StationQuery | None = None
        self._asked_query: StationQuery | None = None
        self._shown_query: StationQuery | None = None
        self._page_full = False
        self._logos_wanted: deque[Station] = deque()
        self._connecting: Station | None = None
        self._stop_asked = False
        return self._stations

    @Slot(QModelIndex)
    def _country_chosen(self, where: QModelIndex) -> None:
        """Put the flags away and ask for that country's stations.

        A style that also activates on a single click sends one press twice;
        the second asks nothing, since a search in flight for the same
        country answers it (`_ask_for`).
        """
        country = self._flags.country_at(where)
        if country is not None:
            self.show_country(country)

    def show_country(self, country: Country) -> None:
        """Put the flags away; ask for the country's stations, filtered (FR-R67)."""
        self._country = country
        self.show_flags(False)
        self._stations.show_stations((), adding=False)
        self._logos_wanted.clear()
        self._shown_query = None
        self._page_full = False
        self.statusBar().showMessage(
            LOOKING.format(country=country.name), STATUS_TIMEOUT_MS
        )
        asked = StationQuery(countrycode=country.code)
        self._ask_for(self._station_filter.applied_to(asked))

    @Slot()
    def _more_stations(self) -> None:
        """Ask for the next page, while the last was full and none is asked."""
        shown = self._shown_query
        if shown is None or not self._page_full or self._searching.running:
            return
        self._ask_for(shown.next_page())

    def _ask_for(self, query: StationQuery) -> None:
        """Ask for one page; one already in flight is answered first."""
        self._wanted_query = query
        if self._radio is None or self._searching.running:
            return
        self._asked_query = query
        radio = self._radio
        self._searching.start(
            lambda: (query, radio.stations(query)), self._found, self._not_found
        )

    def _found(self, answer: tuple[StationQuery, tuple[Station, ...]]) -> None:
        """Show a page that is still wanted; ask for the wanted one otherwise."""
        query, stations = answer
        if query != self._wanted_query:
            self._ask_for(self._wanted_query)
            return
        adding = query.offset > 0
        self._stations.show_stations(stations, adding=adding)
        self._shown_query = query
        self._page_full = len(stations) == PAGE_SIZE
        if not stations and not adding:
            self.statusBar().showMessage(
                none_found(self._country.name, self._station_filter.worded()),
                STATUS_TIMEOUT_MS,
            )
        self.want_logos(stations)
        self._show_transport()

    def _not_found(self, error: Exception) -> None:
        """Say the directory could not be reached, unless no longer wanted."""
        if self._asked_query != self._wanted_query:
            self._ask_for(self._wanted_query)
            return
        self.statusBar().showMessage(
            UNREACHABLE.format(reason=error), UNPLAYABLE_MESSAGE_MS
        )

    def want_logos(self, stations: tuple[Station, ...]) -> None:
        """Fetch the logos of these stations not held or asked for already."""
        wanted = self._logos_wanted
        wanted.extend(
            station
            for station in stations
            if not self._station_pictures.holds(station.uuid) and station not in wanted
        )
        self._next_logo()

    def _next_logo(self) -> None:
        """Fetch the next logo wanted, one at a time."""
        if self._radio is None or self._fetching_logo.running:
            return
        if not self._logos_wanted:
            return
        station = self._logos_wanted.popleft()
        radio = self._radio
        self._fetching_logo.start(
            lambda: (station, radio.logo(station)),
            self._logo_held,
            self._logo_failed,
        )

    def _logo_held(self, answer) -> None:
        """Draw a logo that arrived, then fetch the next."""
        station, path = answer
        if path is not None:
            self._station_pictures.logos[station.uuid] = path
            self._stations.redraw(station.uuid)
            self._sidebar.redraw(station.uuid)
            self.refresh_station_view()
        self._next_logo()

    def _logo_failed(self, error: Exception) -> None:
        """Write down why a logo could not be had; its tile keeps its initials."""
        self._note(LOGO_FAILED.format(error=error))
        self._next_logo()

    @Slot(QModelIndex)
    def _station_chosen(self, where: QModelIndex) -> None:
        """Play the station chosen with Enter or a double click."""
        station = self._stations.station_at(where)
        if station is not None:
            self.play_station(station)

    def play_station(self, station: Station) -> None:
        """Start a station off the interface thread; one start at a time."""
        if self._radio is None or self._starting.running:
            return
        self.end_play_record()
        self._connecting = station
        self._stop_asked = False
        player = self._radio.player
        self._starting.start(
            lambda: player.play(station), self._station_started, self._station_failed
        )
        self._show_transport()

    def _station_started(self, _report: object) -> None:
        """Let it play, unless a stop came while it connected.

        Leaving Radio mode stops the station too (`leave_radio`), so it arrives
        here as a stop asked for. A station let go unheard is not recorded as
        played; it did start, which clears its failures (FR-R34).
        """
        station, self._connecting = self._connecting, None
        self._report_health(station, self._radio.library.started)
        if self._stop_asked:
            self._radio.player.stop()
        else:
            self.begin_play_record(station)
            self.show_station_view()
        self._show_transport()

    def follow_output(self) -> None:
        """Take the station playing to where the output now is (FR-R73).

        Asked wherever the library's track would be reopened in place: a
        device chosen, the chosen one back, a new default followed. One still
        connecting opens there anyway; one stopped stays stopped. The move is
        connecting again, so the foot says so meanwhile and a Stop holds.
        """
        if self._radio is None or self._starting.running:
            return
        player = self._radio.player
        if player.status().state is StreamState.STOPPED:
            return
        self._connecting = player.station
        self._stop_asked = False
        self._starting.start(
            player.reconnect, self._station_moved, self._station_refused
        )
        self._show_transport()

    @Slot()
    def output_lost(self) -> None:
        """The device the sound was going to went away (FR-R83).

        A station on it is disconnected and reads as stopped, so Play is
        offered for it at once. It stays in hand and in view: one press plays
        it again wherever the output now is, with no Stop and no trip to the
        flags first. Nothing starts by itself. A library track is already held
        where it was by the engine; its buttons are redrawn all the same.
        """
        self._note("the stream's sound output went away")
        if self._radio is not None and self._radio.player.let_go_of_a_lost_device():
            self.end_play_record()
            self.statusBar().showMessage(DEVICE_WENT_MESSAGE, STATUS_TIMEOUT_MS)
        self._show_transport()

    def _station_moved(self, _report: object) -> None:
        """The same listen on another device; nothing more to record."""
        self._connecting = None
        if self._stop_asked:
            self._radio.player.stop()
        self._show_transport()

    def _station_failed(self, error: Exception) -> None:
        """A station that would not start counts one more failure (FR-R34).

        A refused move to another device is not one: the device failed there,
        not the station, so `follow_output` reports straight to the refusal.
        """
        if self._connecting is not None:
            self._report_health(self._connecting, self._radio.library.failed)
        self._station_refused(error)

    def _report_health(self, station: Station, report) -> None:
        """Tell the library how a start went, then draw the station as it stands."""
        report(station.uuid)
        self._stations.redraw(station.uuid)
        self._sidebar.redraw(station.uuid)

    def _station_refused(self, error: Exception) -> None:
        """Say why the station did not start (FR-R56)."""
        self._connecting = None
        self.statusBar().showMessage(str(error), UNPLAYABLE_MESSAGE_MS)
        self._show_transport()

    def hold_station(self) -> None:
        """Remember a stop asked for while a station is still connecting."""
        if self._connecting is not None:
            self._stop_asked = True

    def station_in_hand(self) -> Station | None:
        """The sidebar's highlight while it has the keyboard; else the grid's.

        The last played when neither has one (FR-R63).
        """
        chosen = self.sidebar_station()
        if chosen is not None:
            return chosen
        if not self.showing_flags:
            highlighted = self._stations.station_at(self._stations.currentIndex())
            if highlighted is not None:
                return highlighted
        if self._radio is None:
            return None
        return self._radio.player.station

    @property
    def radio_errands_in_flight(self) -> bool:
        """Whether any radio errand is still running on its own thread.

        Read on the way out, as `lookups_in_flight` is: a station connecting
        or a directory request cannot be stopped part way; a running thread
        destroyed under it ends the process (`unwinding.left_with`).
        """
        runners = (
            self._searching,
            self._fetching_logo,
            self._starting,
            self._fetching_choices,
        )
        return any(runner.running for runner in runners)

    def radio_live(self) -> bool:
        """Whether a station is connecting, playing or trying to reconnect."""
        if self._connecting is not None:
            return True
        if self._radio is None:
            return False
        return self._radio.player.status().state is not StreamState.STOPPED

    def press_radio_play(self) -> None:
        """Play the station in hand, where there is one."""
        station = self.station_in_hand()
        if station is not None:
            self.play_station(station)

    def space_in_radio(self) -> bool:
        """Spend Space in Radio mode: play the station in hand, else stop it."""
        if not self.radio_mode:
            return False
        if self.radio_live():
            self.stop_playback()
        else:
            self.press_radio_play()
        return True

    def station_words(self) -> str:
        """What the foot says about the radio now."""
        if self._radio is None:
            return ""
        return station_line(self._radio.player.status(), self._connecting)

    def show_radio_size(self, size: CoverSize) -> None:
        """Draw the flags and the stations at the art size (FR-R45)."""
        self._flags.show_size(int(size))
        self._stations.show_size(int(size))

    def show_station_appearance(self, mode: Mode) -> None:
        """Draw the initials tiles in this appearance's colours."""
        self._station_pictures.palette = palette_for(mode)
        self._stations.redraw()
        self._sidebar.redraw()
