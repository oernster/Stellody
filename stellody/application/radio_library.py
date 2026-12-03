"""What Radio mode remembers, as use cases (RADIO.md section 13).

Favourites in the listener's order under their chosen names, what was played,
the listener's own stations, how often each has failed and the M3U file
favourites travel in. The rules are the domain's; this decides when each is
applied and hands the results to the store. Time is handed in.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from stellody.application.radio_ports import RadioStore
from stellody.domain.radio import Station
from stellody.domain.radio_library import (
    Favourite,
    M3uEntry,
    Played,
    custom_number,
    custom_station,
    m3u_entries,
    m3u_text,
    placed,
    recent,
)

Clock = Callable[[], float]
# Puts text in the file at a path the listener chose; raises OSError when it
# cannot (`infrastructure/atomic.py`).
TextWriter = Callable[[str, str], None]
# A placeholder number for checking an address before the store numbers it.
UNNUMBERED = 0


class RadioLibrary:
    """Favourites, history, the listener's own stations and their health."""

    def __init__(self, store: RadioStore, clock: Clock, write: TextWriter) -> None:
        self._store = store
        self._clock = clock
        self._write = write

    def favourites(self) -> tuple[Favourite, ...]:
        """Every favourite, in the listener's order."""
        return self._store.favourites()

    def is_favourite(self, uuid: str) -> bool:
        """Whether a station is among the favourites."""
        return any(f.station.uuid == uuid for f in self._store.favourites())

    def add_favourite(self, station: Station) -> None:
        """Keep `station` as a favourite, last in order; once only."""
        if self.is_favourite(station.uuid):
            return
        held = self._store.favourites()
        order = max((f.order for f in held), default=-1) + 1
        now = self._clock()
        self._store.save_station(station, now)
        self._store.put_favourite(Favourite(station=station, added_at=now, order=order))

    def remove_favourite(self, uuid: str) -> None:
        """Forget a favourite."""
        self._store.remove_favourite(uuid)

    def rename_favourite(self, uuid: str, name: str) -> None:
        """Show a favourite under the listener's name; blank restores its own."""
        for favourite in self._store.favourites():
            if favourite.station.uuid == uuid:
                self._store.put_favourite(favourite.renamed(name))

    def reorder_favourites(self, uuids: tuple[str, ...]) -> None:
        """Put the favourites in this order; any not named keep their place after."""
        held = self._store.favourites()
        ranked = [f for u in uuids for f in held if f.station.uuid == u]
        rest = [f for f in held if f not in ranked]
        for order, favourite in enumerate(ranked + rest):
            self._store.put_favourite(
                Favourite(
                    favourite.station,
                    favourite.added_at,
                    order,
                    favourite.custom_name,
                )
            )

    def place_favourite(self, station: Station, row: int) -> None:
        """Keep `station` as a favourite before what stands at `row` (FR-R61)."""
        self.add_favourite(station)
        order = tuple(f.station.uuid for f in self._store.favourites())
        self.reorder_favourites(placed(order, station.uuid, row))

    def record_play(
        self, station: Station, started_at: float, duration_s: float
    ) -> None:
        """Keep one play of `station`; the station is kept with it."""
        self._store.save_station(station, self._clock())
        self._store.record_play(Played(station.uuid, started_at, duration_s))

    def begin_play(self, station: Station) -> Played:
        """Keep a play of `station` starting now, its length not yet known."""
        started = Played(station.uuid, self._clock())
        self.record_play(station, started.played_at, started.duration_s)
        return started

    def end_play(self, started: Played) -> None:
        """Keep how long the play `begin_play` answered with lasted (FR-R64)."""
        lasted = self._clock() - started.played_at
        self._store.finish_play(replace(started, duration_s=lasted))

    def recent_stations(self) -> tuple[Station, ...]:
        """Each station played, newest first, as many as the store still knows."""
        found = (self._store.station(uuid) for uuid in recent(self._store.plays()))
        return tuple(station for station in found if station is not None)

    def add_custom(self, name: str, url: str) -> Station:
        """Keep a station of the listener's own; ValueError for a bad address."""
        checked = custom_station(UNNUMBERED, name, url)
        return self._store.add_custom(checked.name, checked.url, self._clock())

    def customs(self) -> tuple[Station, ...]:
        """The listener's own stations."""
        return self._store.customs()

    def remove_custom(self, uuid: str) -> None:
        """Forget one of the listener's own stations; another identity is ignored."""
        number = custom_number(uuid)
        if number is not None:
            self._store.remove_custom(uuid, number)

    def failed(self, uuid: str) -> None:
        """Count one more failed play in a row (FR-R34)."""
        self._store.set_health(uuid, self._store.health(uuid).failed(self._clock()))

    def started(self, uuid: str) -> None:
        """A play started, which clears the count."""
        if self._store.health(uuid).failures:
            self._store.set_health(uuid, self._store.health(uuid).started())

    def may_be_offline(self, uuid: str) -> bool:
        """Whether a station has failed often enough in a row to say so."""
        return self._store.health(uuid).may_be_offline

    def export_m3u(self) -> str:
        """The favourites as an extended M3U, each under its shown name."""
        return m3u_text(
            M3uEntry(f.name, f.station.stream_url) for f in self._store.favourites()
        )

    def export_m3u_to(self, path: str) -> int:
        """Write the favourites as M3U to `path`; how many were written.

        Raises OSError when the file cannot be written, leaving any file
        already there as it was.
        """
        self._write(path, self.export_m3u())
        return len(self._store.favourites())

    def import_m3u(self, text: str) -> int:
        """Add an M3U's entries to the favourites; how many were added.

        Each is matched to a known station by address first; any other becomes
        a station of the listener's own (FR-R35).
        """
        added = 0
        for entry in m3u_entries(text):
            station = self._store.station_by_address(entry.url)
            if station is None:
                station = self.add_custom(entry.name, entry.url)
            if not self.is_favourite(station.uuid):
                self.add_favourite(station)
                if entry.name != station.name:
                    self.rename_favourite(station.uuid, entry.name)
                added += 1
        return added
