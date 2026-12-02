"""Radio mode's tables in the library database (RADIO.md section 13).

In the library database by Oliver's ruling, so migrations, backup and restore
and the setting aside of a database that will not open all reach them with
nothing added. Created by schema step 2 (`database_schema.STEPS`), which runs
on every open and changes nothing where the tables are already there.

Each table is prefixed `radio_`, so nothing here can be mistaken for the
library's own. The music files are never involved.

`SqliteRadioStore` opens its own connection to the file, as the scan does:
write ahead logging lets it and the window's store share it. The window's own
radio store borrows the library store's connection instead (`sharing`).
"""

from __future__ import annotations

import contextlib
import sqlite3

from stellody.domain.radio import TAG_SEPARATOR, Station
from stellody.domain.radio_library import (
    Favourite,
    Played,
    StationHealth,
    custom_station,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS radio_stations (
    uuid TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    url TEXT NOT NULL,
    url_resolved TEXT NOT NULL DEFAULT '',
    homepage TEXT NOT NULL DEFAULT '',
    favicon TEXT NOT NULL DEFAULT '',
    country TEXT NOT NULL DEFAULT '',
    countrycode TEXT NOT NULL DEFAULT '',
    language TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT '',
    codec TEXT NOT NULL DEFAULT '',
    bitrate INTEGER NOT NULL DEFAULT 0,
    hls INTEGER NOT NULL DEFAULT 0,
    last_seen REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS radio_favourites (
    uuid TEXT PRIMARY KEY,
    added_at REAL NOT NULL,
    sort_order INTEGER NOT NULL,
    custom_name TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS radio_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid TEXT NOT NULL,
    played_at REAL NOT NULL,
    duration_s REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS radio_custom (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    url TEXT NOT NULL,
    logo_path TEXT NOT NULL DEFAULT '',
    added_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS radio_health (
    uuid TEXT PRIMARY KEY,
    consecutive_failures INTEGER NOT NULL DEFAULT 0,
    last_failure_at REAL
);
CREATE TABLE IF NOT EXISTS radio_logos (
    uuid TEXT PRIMARY KEY,
    source_url TEXT NOT NULL,
    local_path TEXT NOT NULL DEFAULT '',
    fetched_at REAL NOT NULL,
    status TEXT NOT NULL
);
"""

STATION_COLUMNS = (
    "uuid, name, url, url_resolved, homepage, favicon, country, countrycode, "
    "language, tags, codec, bitrate, hls"
)


def ensure_tables(connection: sqlite3.Connection) -> bool:
    """Create the radio tables where they are missing (schema step 2)."""
    connection.executescript(SCHEMA)
    connection.commit()
    return True


def _station(row: sqlite3.Row) -> Station:
    """A stored row as a station."""
    tags = tuple(tag for tag in row["tags"].split(TAG_SEPARATOR) if tag)
    return Station(
        uuid=row["uuid"],
        name=row["name"],
        url=row["url"],
        url_resolved=row["url_resolved"],
        homepage=row["homepage"],
        favicon=row["favicon"],
        country=row["country"],
        countrycode=row["countrycode"],
        language=row["language"],
        tags=tags,
        codec=row["codec"],
        bitrate=row["bitrate"],
        hls=bool(row["hls"]),
    )


class SqliteRadioStore:
    """The `RadioStore` port over the library database's radio tables."""

    def __init__(self, database: str) -> None:
        self._connection = sqlite3.connect(database, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        try:
            ensure_tables(self._connection)
        except Exception:
            self._connection.close()
            raise

    @classmethod
    def sharing(cls, connection: sqlite3.Connection) -> SqliteRadioStore:
        """A store over a connection its opener keeps and closes; never close it.

        The window's favourites and history are read and written on the
        interface thread, where the library store's connection already is, so
        they borrow it rather than hold a second one nothing would close. That
        connection refuses any other thread, which keeps them there.
        """
        store = cls.__new__(cls)
        store._connection = connection
        ensure_tables(connection)
        return store

    def close(self) -> None:
        """Release the database handle."""
        self._connection.close()

    def save_station(self, station: Station, seen_at: float) -> None:
        """Keep everything needed to play `station` without the directory."""
        with self._connection:
            self._connection.execute(
                f"INSERT OR REPLACE INTO radio_stations ({STATION_COLUMNS}, "
                "last_seen) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    station.uuid,
                    station.name,
                    station.url,
                    station.url_resolved,
                    station.homepage,
                    station.favicon,
                    station.country,
                    station.countrycode,
                    station.language,
                    TAG_SEPARATOR.join(station.tags),
                    station.codec,
                    station.bitrate,
                    int(station.hls),
                    seen_at,
                ),
            )

    def station(self, uuid: str) -> Station | None:
        """The station kept under `uuid`; None when none is."""
        row = self._connection.execute(
            f"SELECT {STATION_COLUMNS} FROM radio_stations WHERE uuid = ?", (uuid,)
        ).fetchone()
        return None if row is None else _station(row)

    def station_by_address(self, url: str) -> Station | None:
        """A kept station whose either address is `url`; None when none is."""
        row = self._connection.execute(
            f"SELECT {STATION_COLUMNS} FROM radio_stations "
            "WHERE url = ? OR url_resolved = ? ORDER BY last_seen DESC",
            (url, url),
        ).fetchone()
        return None if row is None else _station(row)

    def favourites(self) -> tuple[Favourite, ...]:
        """Every favourite in the listener's order, each with its station."""
        rows = self._connection.execute(
            f"SELECT f.added_at, f.sort_order, f.custom_name, "
            f"{', '.join('s.' + c.strip() for c in STATION_COLUMNS.split(','))} "
            "FROM radio_favourites f JOIN radio_stations s ON s.uuid = f.uuid "
            "ORDER BY f.sort_order, f.added_at"
        ).fetchall()
        return tuple(
            Favourite(
                station=_station(row),
                added_at=row["added_at"],
                order=row["sort_order"],
                custom_name=row["custom_name"],
            )
            for row in rows
        )

    def put_favourite(self, favourite: Favourite) -> None:
        """Keep a favourite as given, its station already saved."""
        with self._connection:
            self._connection.execute(
                "INSERT OR REPLACE INTO radio_favourites "
                "(uuid, added_at, sort_order, custom_name) VALUES (?, ?, ?, ?)",
                (
                    favourite.station.uuid,
                    favourite.added_at,
                    favourite.order,
                    favourite.custom_name,
                ),
            )

    def remove_favourite(self, uuid: str) -> None:
        """Forget a favourite; the station itself stays known."""
        with self._connection:
            self._connection.execute(
                "DELETE FROM radio_favourites WHERE uuid = ?", (uuid,)
            )

    def record_play(self, played: Played) -> None:
        """Keep one play."""
        with self._connection:
            self._connection.execute(
                "INSERT INTO radio_history (uuid, played_at, duration_s) "
                "VALUES (?, ?, ?)",
                (played.uuid, played.played_at, played.duration_s),
            )

    def finish_play(self, played: Played) -> None:
        """Keep how long the play begun at `played.played_at` lasted."""
        with self._connection:
            self._connection.execute(
                "UPDATE radio_history SET duration_s = ? "
                "WHERE uuid = ? AND played_at = ?",
                (played.duration_s, played.uuid, played.played_at),
            )

    def plays(self) -> tuple[Played, ...]:
        """Every play kept, oldest first."""
        rows = self._connection.execute(
            "SELECT uuid, played_at, duration_s FROM radio_history ORDER BY id"
        ).fetchall()
        return tuple(Played(row[0], row[1], row[2]) for row in rows)

    def add_custom(self, name: str, url: str, added_at: float) -> Station:
        """Keep a station of the listener's own; it as a station."""
        with self._connection:
            number = self._connection.execute(
                "INSERT INTO radio_custom (name, url, added_at) VALUES (?, ?, ?)",
                (name, url, added_at),
            ).lastrowid
        station = custom_station(int(number), name, url)
        self.save_station(station, added_at)
        return station

    def customs(self) -> tuple[Station, ...]:
        """The listener's own stations, in the order they were added."""
        rows = self._connection.execute(
            "SELECT id, name, url FROM radio_custom ORDER BY id"
        ).fetchall()
        return tuple(custom_station(row[0], row[1], row[2]) for row in rows)

    def remove_custom(self, uuid: str, number: int) -> None:
        """Forget one of the listener's own stations everywhere it is kept."""
        with self._connection:
            self._connection.execute("DELETE FROM radio_custom WHERE id = ?", (number,))
            for table in ("radio_favourites", "radio_stations", "radio_health"):
                self._connection.execute(f"DELETE FROM {table} WHERE uuid = ?", (uuid,))

    def health(self, uuid: str) -> StationHealth:
        """How the station's recent plays went; untroubled when unrecorded."""
        row = self._connection.execute(
            "SELECT consecutive_failures, last_failure_at FROM radio_health "
            "WHERE uuid = ?",
            (uuid,),
        ).fetchone()
        return StationHealth() if row is None else StationHealth(row[0], row[1])

    def set_health(self, uuid: str, health: StationHealth) -> None:
        """Keep how the station's recent plays went."""
        with self._connection:
            self._connection.execute(
                "INSERT OR REPLACE INTO radio_health "
                "(uuid, consecutive_failures, last_failure_at) VALUES (?, ?, ?)",
                (uuid, health.failures, health.last_failure_at),
            )

    def logo(self, uuid: str) -> tuple[str, str] | None:
        """The logo kept for a station, as (local path, status); None if never."""
        row = self._connection.execute(
            "SELECT local_path, status FROM radio_logos WHERE uuid = ?", (uuid,)
        ).fetchone()
        return None if row is None else (row[0], row[1])

    def set_logo(
        self, uuid: str, source_url: str, local_path: str, at: float, status: str
    ) -> None:
        """Record what fetching a station's logo came to."""
        with self._connection:
            self._connection.execute(
                "INSERT OR REPLACE INTO radio_logos "
                "(uuid, source_url, local_path, fetched_at, status) "
                "VALUES (?, ?, ?, ?, ?)",
                (uuid, source_url, local_path, at, status),
            )


class LogoRecordsOnDemand:
    """The logo cache's records, each read or write on a connection of its own.

    Logos are fetched off the interface thread by errands that come and go, so
    a connection held for the cache would outlive every one of them and be
    closed by nothing: measured as an unclosed database for each window built.
    Opening one per call costs a schema check against a database already open
    elsewhere, which is nothing beside the fetch it records.
    """

    def __init__(self, database: str) -> None:
        self._database = database

    def logo(self, uuid: str) -> tuple[str, str] | None:
        """The logo kept for a station, as (local path, status); None if never."""
        with contextlib.closing(SqliteRadioStore(self._database)) as store:
            return store.logo(uuid)

    def set_logo(
        self, uuid: str, source_url: str, local_path: str, at: float, status: str
    ) -> None:
        """Record what fetching a station's logo came to."""
        with contextlib.closing(SqliteRadioStore(self._database)) as store:
            store.set_logo(uuid, source_url, local_path, at, status)
