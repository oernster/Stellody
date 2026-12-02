"""What Radio mode remembers, over an in-memory store (RADIO.md section 13)."""

from __future__ import annotations

import pytest

from stellody.application.radio_library import RadioLibrary
from stellody.domain.radio import Station, is_station_uuid
from stellody.domain.radio_library import (
    OFFLINE_AFTER_FAILURES,
    Favourite,
    Played,
    StationHealth,
    custom_station,
)

JAZZ = Station(
    uuid="96062a7b-0601-11e8-ae97-52543be04c81",
    name="Jazz FM",
    url="http://jazz.example/s.pls",
    url_resolved="https://jazz.example/live.mp3",
)
TALK = Station(
    uuid="11111111-2222-3333-4444-555555555555", name="Talk", url="http://t/"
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
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        self.now += 1.0
        return self.now


@pytest.fixture
def library() -> RadioLibrary:
    return RadioLibrary(MemoryStore(), Clock())


def _shown(library: RadioLibrary) -> list[tuple[str, str]]:
    return [(f.name, f.station.stream_url) for f in library.favourites()]


class TestFavourites:
    """FR-R30 and FR-R31."""

    def test_favourites_are_added_once_in_order(self, library) -> None:
        library.add_favourite(JAZZ)
        library.add_favourite(TALK)
        library.add_favourite(JAZZ)
        assert [f.station for f in library.favourites()] == [JAZZ, TALK]
        assert library.is_favourite(TALK.uuid)

    def test_a_favourite_is_renamed_and_removed(self, library) -> None:
        library.add_favourite(JAZZ)
        library.rename_favourite(JAZZ.uuid, "Smooth")
        library.rename_favourite("not-held", "Nothing")
        assert _shown(library) == [("Smooth", JAZZ.stream_url)]
        library.remove_favourite(JAZZ.uuid)
        assert library.favourites() == ()

    def test_favourites_are_reordered_with_the_unnamed_after(self, library) -> None:
        mine = library.add_custom("Mine", "https://me.example/")
        for station in (JAZZ, TALK, mine):
            library.add_favourite(station)
        library.reorder_favourites((TALK.uuid, JAZZ.uuid))
        assert [f.station.name for f in library.favourites()] == [
            "Talk",
            "Jazz FM",
            "Mine",
        ]


class TestHistory:
    """FR-R32."""

    def test_recent_stations_come_newest_first_once_each(self, library) -> None:
        library.record_play(JAZZ, started_at=1.0, duration_s=30.0)
        library.record_play(TALK, started_at=2.0, duration_s=5.0)
        library.record_play(JAZZ, started_at=3.0, duration_s=9.0)
        assert library.recent_stations() == (JAZZ, TALK)

    def test_a_station_the_store_no_longer_knows_is_left_out(self, library) -> None:
        mine = library.add_custom("Mine", "https://me.example/")
        library.record_play(mine, started_at=1.0, duration_s=1.0)
        library.remove_custom(mine.uuid)
        assert library.recent_stations() == ()


class TestCustomStations:
    """FR-R33."""

    def test_a_listener_s_station_is_kept_outside_the_directory(self, library) -> None:
        mine = library.add_custom(" My  stream ", "https://me.example/s")
        assert mine.name == "My stream"
        assert not is_station_uuid(mine.uuid)
        assert library.customs() == (mine,)

    def test_a_bad_address_is_refused(self, library) -> None:
        with pytest.raises(ValueError):
            library.add_custom("Odd", "rtsp://x/")
        assert library.customs() == ()

    def test_removing_a_directory_station_as_one_s_own_does_nothing(
        self, library
    ) -> None:
        library.add_favourite(JAZZ)
        library.remove_custom(JAZZ.uuid)
        assert library.is_favourite(JAZZ.uuid)


class TestHealth:
    """FR-R34."""

    def test_failures_in_a_row_mark_possibly_offline_until_a_start(
        self, library
    ) -> None:
        for _attempt in range(OFFLINE_AFTER_FAILURES):
            library.failed(JAZZ.uuid)
        assert library.may_be_offline(JAZZ.uuid)
        library.started(JAZZ.uuid)
        assert not library.may_be_offline(JAZZ.uuid)

    def test_a_start_with_nothing_to_clear_writes_nothing(self) -> None:
        store = MemoryStore()
        RadioLibrary(store, Clock()).started(JAZZ.uuid)
        assert store.healths == {}


class TestImportExport:
    """FR-R35."""

    def test_export_then_import_gives_the_same_favourites(self, library) -> None:
        mine = library.add_custom("Mine", "https://me.example/")
        for station in (JAZZ, TALK, mine):
            library.add_favourite(station)
        library.rename_favourite(TALK.uuid, "Talk, live")
        fresh = RadioLibrary(MemoryStore(), Clock())
        assert fresh.import_m3u(library.export_m3u()) == 3
        assert _shown(fresh) == _shown(library)

    def test_an_entry_is_matched_to_a_known_station_by_address(self, library) -> None:
        library.record_play(JAZZ, started_at=1.0, duration_s=1.0)
        text = f"#EXTM3U\n#EXTINF:-1,Jazz FM\n{JAZZ.url_resolved}\n"
        assert library.import_m3u(text) == 1
        assert [f.station for f in library.favourites()] == [JAZZ]
        assert library.customs() == ()

    def test_a_matched_entry_keeps_the_file_s_title(self, library) -> None:
        library.record_play(JAZZ, started_at=1.0, duration_s=1.0)
        library.import_m3u(f"#EXTINF:-1,Evening jazz\n{JAZZ.url}\n")
        assert _shown(library) == [("Evening jazz", JAZZ.stream_url)]

    def test_an_entry_already_a_favourite_is_not_added_again(self, library) -> None:
        library.add_favourite(JAZZ)
        assert library.import_m3u(f"#EXTINF:-1,Jazz FM\n{JAZZ.url}\n") == 0
