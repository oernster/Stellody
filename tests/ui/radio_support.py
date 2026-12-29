"""A radio that records rather than connects, for the window's radio tests.

Shared by the tests for switching mode, a country's stations and the sidebar,
so all drive the window against the same stand-ins: a player that never opens
a stream, a directory answering pages it was handed, logos it was told of and
the real library over a store held in memory.
"""

from __future__ import annotations

import pathlib
import threading

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication
from radio_memory import Clock, MemoryStore

from stellody.application.radio_library import RadioLibrary
from stellody.application.radio_playing import RadioStatus
from stellody.application.radio_ports import StationUnavailableError
from stellody.domain.radio import PAGE_SIZE, Facet, FacetKind, Station, StationQuery
from stellody.domain.streaming import NowPlaying, StreamState
from stellody.infrastructure.atomic import written_text

# More rounds than any test chains errands: a search, then a logo per station.
SETTLE_ROUNDS = 400
# The longest a held connection waits for its test, so a test that forgets to
# let go fails in seconds rather than hanging the suite.
CONNECT_WAIT_S = 5
# How far a pixel's red, green and blue may stray in sum from the ring's and
# still count as the ring: antialiased edges blend it with the background.
RING_TOLERANCE = 40


def settled(window) -> None:
    """Let every radio errand end and its answer reach the window.

    An answer can start the next errand (a page, then its logos one by one),
    so the three runners are waited on until none is running.
    """
    runners = (
        window._searching,
        window._fetching_logo,
        window._starting,
        window._fetching_choices,
    )
    for _round in range(SETTLE_ROUNDS):
        for runner in runners:
            runner.wait()
        QApplication.processEvents()
        if not any(runner.running for runner in runners):
            return
    raise AssertionError("the radio errands never settled")


def keep(window, radio, *stations) -> None:
    """Keep these as favourites in order; draw the sidebar."""
    for kept in stations:
        radio.library.add_favourite(kept)
    window.show_sidebar()
    QApplication.processEvents()


def in_grid(window, *stations) -> None:
    """Show these stations in the grid, as a country chosen would."""
    window.show_flags(False)
    window._stations.show_stations(stations, adding=False)
    QApplication.processEvents()


def centre(view, row: int):
    """Where the line or tile at `row` is drawn."""
    return view.visualRect(view.model().index(row, 0)).center()


def ring_pixels(view, ring: str, row: int) -> int:
    """How many pixels of one tile or line are drawn in the ring colour or near it."""
    wanted = QColor(ring)
    image = view.viewport().grab().toImage()
    tile = view.visualRect(view.model().index(row, 0))
    count = 0
    for y in range(tile.top(), tile.bottom() + 1):
        for x in range(tile.left(), tile.right() + 1):
            seen = QColor(image.pixel(x, y))
            apart = (
                abs(seen.red() - wanted.red())
                + abs(seen.green() - wanted.green())
                + abs(seen.blue() - wanted.blue())
            )
            count += apart < RING_TOLERANCE
    return count


def station(number: int, code: str = "GB") -> Station:
    """One ordinary station of a country, named and addressed by number."""
    return Station(
        uuid=f"00000000-0000-0000-0000-{number:012d}",
        name=f"Station {number}",
        url=f"http://station.example/{number}",
        countrycode=code,
    )


def full_page(code: str, first: int = 0) -> tuple[Station, ...]:
    """A page holding as many stations as a page can."""
    return tuple(station(first + number, code) for number in range(PAGE_SIZE))


class StandInPlayer:
    """A radio player that records its plays and stops."""

    def __init__(self) -> None:
        self.station: Station | None = None
        self.state = StreamState.STOPPED
        self.now_playing: NowPlaying | None = None
        self.plays: list[Station] = []
        self.stops = 0
        self.refusal = ""
        # Set by a test that needs a station still connecting when it acts:
        # `play` waits here, on the errand's thread, until the test sets it.
        self.connecting: threading.Event | None = None
        # The stations opened again where the output moved to (FR-R73).
        self.moved: list[Station] = []
        # Set by a test whose device has gone from under the station (FR-R83).
        self.device_lost = False

    def let_go(self) -> bool:
        """Stop a station if one is connected, as the real player does."""
        if self.state is StreamState.STOPPED:
            return False
        self.stop()
        return True

    def let_go_of_a_lost_device(self) -> bool:
        """Stop a station whose device went away, as the real player does."""
        return self.device_lost and self.let_go()

    def reconnect(self) -> None:
        """Open the station in hand again, as the real player does on a move.

        Like the real one it looks for a connection on entry, then connects
        and plays, so a stop landing while it connects is undone unless held.
        """
        if self.state is StreamState.STOPPED or self.station is None:
            return
        if self.connecting is not None:
            self.connecting.wait(CONNECT_WAIT_S)
        self.moved.append(self.station)
        if self.refusal:
            raise StationUnavailableError(self.refusal)
        self.state = StreamState.LIVE

    def play(self, chosen: Station) -> None:
        if self.connecting is not None:
            self.connecting.wait(CONNECT_WAIT_S)
        self.plays.append(chosen)
        self.station = chosen
        if self.refusal:
            raise StationUnavailableError(self.refusal)
        self.state = StreamState.LIVE

    def stop(self) -> None:
        self.stops += 1
        self.state = StreamState.STOPPED

    def status(self) -> RadioStatus:
        return RadioStatus(
            station=self.station, state=self.state, now_playing=self.now_playing
        )


class StandInRadio:
    """The radio service, answering from pages and logos it was handed."""

    def __init__(self) -> None:
        self.player = StandInPlayer()
        self.clock = Clock()
        self.store = MemoryStore()
        self.library = RadioLibrary(self.store, self.clock, written_text)
        self.pages: dict[tuple[str, int], tuple[Station, ...]] = {}
        self.asked: list[StationQuery] = []
        self.logos: dict[str, pathlib.Path] = {}
        self.logos_asked: list[str] = []
        self.lists: dict[FacetKind, tuple[Facet, ...]] = {}
        self.facets_asked: list[FacetKind] = []
        self.unreachable = ""

    def stations(self, query: StationQuery) -> tuple[Station, ...]:
        self.asked.append(query)
        if self.unreachable:
            raise OSError(self.unreachable)
        return self.pages.get((query.countrycode, query.offset), ())

    def facets(self, kind: FacetKind) -> tuple[Facet, ...]:
        self.facets_asked.append(kind)
        if self.unreachable:
            raise OSError(self.unreachable)
        return self.lists.get(kind, ())

    def logo(self, chosen: Station) -> pathlib.Path | None:
        self.logos_asked.append(chosen.uuid)
        return self.logos.get(chosen.uuid)
