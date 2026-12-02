"""Radio mode's tables against a real SQLite file (RADIO.md section 13)."""

from __future__ import annotations

import gc
import sqlite3
import threading
import warnings
from contextlib import closing

import pytest

from stellody.domain.radio import Station
from stellody.domain.radio_library import Favourite, Played, StationHealth
from stellody.infrastructure import database_schema
from stellody.infrastructure.radio_rows import LogoRecordsOnDemand, SqliteRadioStore
from stellody.infrastructure.store import SqliteLibraryStore

STATION = Station(
    uuid="96062a7b-0601-11e8-ae97-52543be04c81",
    name="Jazz FM",
    url="http://jazz.example/s.pls",
    url_resolved="https://jazz.example/live.mp3",
    favicon="https://jazz.example/logo.png",
    countrycode="GB",
    tags=("jazz", "smooth jazz"),
    codec="MP3",
    bitrate=128,
    hls=True,
)
OTHER = Station(
    uuid="11111111-2222-3333-4444-555555555555", name="Talk", url="http://t/"
)


@pytest.fixture
def store(tmp_path):
    made = SqliteRadioStore(str(tmp_path / "library.sqlite3"))
    yield made
    made.close()


def test_a_library_opened_today_carries_the_radio_tables(tmp_path) -> None:
    path = str(tmp_path / "library.sqlite3")
    SqliteLibraryStore(path).close()
    # Closed explicitly: a connection's own `with` commits but never closes.
    with closing(sqlite3.connect(path)) as connection:
        assert database_schema.schema_of(connection) == database_schema.NEWEST
        tables = {
            row[0] for row in connection.execute("SELECT name FROM sqlite_master")
        }
    assert {"radio_stations", "radio_favourites", "radio_history"} <= tables


class TestFavourites:
    """FR-R30 and FR-R31."""

    def test_a_favourite_keeps_everything_needed_to_play(self, store) -> None:
        store.save_station(STATION, seen_at=1.0)
        store.put_favourite(Favourite(station=STATION, added_at=2.0, order=0))
        (kept,) = store.favourites()
        assert kept.station == STATION
        assert kept.station.stream_url == STATION.url_resolved

    def test_favourites_come_in_the_listener_s_order_with_their_names(
        self, store
    ) -> None:
        for station in (STATION, OTHER):
            store.save_station(station, seen_at=1.0)
        store.put_favourite(Favourite(station=STATION, added_at=1.0, order=1))
        store.put_favourite(Favourite(OTHER, added_at=2.0, order=0, custom_name="Mine"))
        assert [f.name for f in store.favourites()] == ["Mine", "Jazz FM"]
        store.remove_favourite(OTHER.uuid)
        assert [f.name for f in store.favourites()] == ["Jazz FM"]
        assert store.station(OTHER.uuid) == OTHER

    def test_a_station_is_found_by_either_address(self, store) -> None:
        store.save_station(STATION, seen_at=1.0)
        assert store.station_by_address(STATION.url) == STATION
        assert store.station_by_address(STATION.url_resolved) == STATION
        assert store.station_by_address("http://nowhere/") is None
        assert store.station("unknown") is None


def test_plays_are_kept_in_order(store) -> None:
    store.record_play(Played(OTHER.uuid, 5.0, 60.0))
    store.record_play(Played(STATION.uuid, 9.0, 1.5))
    assert store.plays() == (
        Played(OTHER.uuid, 5.0, 60.0),
        Played(STATION.uuid, 9.0, 1.5),
    )


def test_a_play_is_finished_with_how_long_it_lasted(store) -> None:
    """FR-R64: only the play begun at that moment takes the length."""
    store.record_play(Played(STATION.uuid, 5.0))
    store.record_play(Played(STATION.uuid, 9.0))
    store.finish_play(Played(STATION.uuid, 5.0, 42.0))
    assert store.plays() == (
        Played(STATION.uuid, 5.0, 42.0),
        Played(STATION.uuid, 9.0, 0.0),
    )


class TestBorrowed:
    """The window's radio store rides on the library store's connection."""

    def test_it_keeps_what_it_is_given_and_closes_with_its_lender(
        self, tmp_path
    ) -> None:
        library = SqliteLibraryStore(str(tmp_path / "library.sqlite3"))
        radio = library.radio_store()
        radio.save_station(STATION, seen_at=1.0)
        assert radio.station(STATION.uuid) == STATION
        library.close()
        with pytest.raises(sqlite3.ProgrammingError):
            radio.station(STATION.uuid)

    def test_it_refuses_any_thread_but_the_window_s(self, tmp_path) -> None:
        library = SqliteLibraryStore(str(tmp_path / "library.sqlite3"))
        radio = library.radio_store()
        refused: list[Exception] = []

        def elsewhere() -> None:
            try:
                radio.favourites()
            except sqlite3.ProgrammingError as error:
                refused.append(error)

        thread = threading.Thread(target=elsewhere)
        thread.start()
        thread.join()
        library.close()
        assert refused


def test_the_listener_s_own_stations_are_kept_and_forgotten_whole(store) -> None:
    mine = store.add_custom("My stream", "https://me.example/s", added_at=3.0)
    assert store.customs() == (mine,)
    assert store.station(mine.uuid) == mine
    store.put_favourite(Favourite(station=mine, added_at=3.0, order=0))
    store.remove_custom(mine.uuid, int(mine.uuid.rsplit("-", 1)[1]))
    assert store.customs() == ()
    assert store.favourites() == ()
    assert store.station(mine.uuid) is None


def test_health_is_kept_and_defaults_to_untroubled(store) -> None:
    assert store.health(STATION.uuid) == StationHealth()
    store.set_health(STATION.uuid, StationHealth(failures=3, last_failure_at=7.0))
    assert store.health(STATION.uuid) == StationHealth(3, 7.0)


def test_a_logo_record_is_kept(store) -> None:
    assert store.logo(STATION.uuid) is None
    store.set_logo(STATION.uuid, STATION.favicon, "/x/logo.png", 4.0, "held")
    assert store.logo(STATION.uuid) == ("/x/logo.png", "held")


def test_records_on_demand_keep_a_logo_and_hold_nothing_open(tmp_path) -> None:
    """Each call opens and closes its own connection, so none is left open.

    Recorded here rather than by a warnings filter: an unclosed connection
    warns as it is collected, which a filter turning warnings into errors
    does not fail a test on (measured with a planted leak).
    """
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ResourceWarning)
        records = LogoRecordsOnDemand(str(tmp_path / "library.sqlite3"))
        assert records.logo(STATION.uuid) is None
        records.set_logo(STATION.uuid, STATION.favicon, "/x/logo.png", 4.0, "held")
        assert records.logo(STATION.uuid) == ("/x/logo.png", "held")
        gc.collect()
    assert not [w for w in caught if issubclass(w.category, ResourceWarning)]
