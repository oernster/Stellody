"""A radio store held in dictionaries, for tests that keep stations.

Shared by the library's own tests and the window's sidebar tests, so both
keep favourites and plays against the same stand-in rather than two that
could come to disagree.
"""

from __future__ import annotations

from dataclasses import replace

from stellody.domain.radio import Station
from stellody.domain.radio_library import (
    Favourite,
    Played,
    StationHealth,
    custom_station,
)


class MemoryStore:
    """A RadioStore held in dictionaries."""

    def __init__(self) -> None:
        self.stations: dict[str, Station] = {}
        self.kept: dict[str, Favourite] = {}
        self.played: list[Played] = []
        self.own: dict[int, Station] = {}
        self.healths: dict[str, StationHealth] = {}

    def save_station(self, station, seen_at):
        self.stations[station.uuid] = station

    def station(self, uuid):
        return self.stations.get(uuid)

    def station_by_address(self, url):
        return next(
            (s for s in self.stations.values() if url in (s.url, s.url_resolved)),
            None,
        )

    def favourites(self):
        return tuple(sorted(self.kept.values(), key=lambda f: (f.order, f.added_at)))

    def put_favourite(self, favourite):
        self.kept[favourite.station.uuid] = favourite

    def remove_favourite(self, uuid):
        self.kept.pop(uuid, None)

    def record_play(self, played):
        self.played.append(played)

    def finish_play(self, played):
        self.played = [
            (
                replace(p, duration_s=played.duration_s)
                if (p.uuid, p.played_at) == (played.uuid, played.played_at)
                else p
            )
            for p in self.played
        ]

    def plays(self):
        return tuple(self.played)

    def add_custom(self, name, url, added_at):
        number = len(self.own) + 1
        station = custom_station(number, name, url)
        self.own[number] = station
        self.stations[station.uuid] = station
        return station

    def customs(self):
        return tuple(self.own.values())

    def remove_custom(self, uuid, number):
        self.own.pop(number, None)
        self.stations.pop(uuid, None)
        self.kept.pop(uuid, None)

    def health(self, uuid):
        return self.healths.get(uuid, StationHealth())

    def set_health(self, uuid, health):
        self.healths[uuid] = health


class Clock:
    """A clock that moves on a second each time it is read."""

    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        self.now += 1.0
        return self.now


class Written:
    """A writer keeping each file's text by path instead of touching the disk."""

    def __init__(self) -> None:
        self.files: dict[str, str] = {}

    def __call__(self, path: str, text: str) -> None:
        self.files[path] = text
