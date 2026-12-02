"""The SQLite store: everything Stellody knows; everything it writes.

Raw tag values are persisted rather than resolved ones, so improving the
resolution rules takes effect on the next load without rescanning a library.
Files that vanish are flagged absent, never deleted.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping

from stellody.application.listening import ListeningUnwritable
from stellody.application.values import FolderRecord
from stellody.domain.listening import Listening
from stellody.domain.overrides import AlbumEdit, Override
from stellody.infrastructure import (
    album_edit_rows,
    database_schema,
    folder_rows,
    override_rows,
    stored_dates,
)
from stellody.infrastructure.radio_rows import SqliteRadioStore

UNIT_SEPARATOR = "\x1f"

SCHEMA = """
CREATE TABLE IF NOT EXISTS folders (
    folder            TEXT PRIMARY KEY,
    art_path          TEXT NOT NULL DEFAULT '',
    has_embedded_art  INTEGER NOT NULL DEFAULT 0,
    derivation        INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS files (
    path      TEXT PRIMARY KEY,
    folder    TEXT NOT NULL,
    file_name TEXT NOT NULL,
    size      INTEGER NOT NULL,
    mtime     INTEGER NOT NULL,
    present   INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS sidecars (
    path      TEXT PRIMARY KEY,
    folder    TEXT NOT NULL,
    file_name TEXT NOT NULL,
    size      INTEGER NOT NULL,
    mtime     INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sources (
    id           INTEGER PRIMARY KEY,
    folder       TEXT NOT NULL,
    path         TEXT NOT NULL,
    file_name    TEXT NOT NULL,
    start_frame  INTEGER NOT NULL DEFAULT 0,
    end_frame    INTEGER,
    duration_ms  INTEGER NOT NULL DEFAULT 0,
    sample_rate  INTEGER NOT NULL DEFAULT 0,
    bit_depth    INTEGER NOT NULL DEFAULT 0,
    album        TEXT NOT NULL DEFAULT '',
    album_artist TEXT NOT NULL DEFAULT '',
    artists      TEXT NOT NULL DEFAULT '',
    title        TEXT NOT NULL DEFAULT '',
    date         TEXT NOT NULL DEFAULT '',
    genre        TEXT NOT NULL DEFAULT '',
    disc         INTEGER,
    track        INTEGER
);
CREATE TABLE IF NOT EXISTS issues (
    id     INTEGER PRIMARY KEY,
    folder TEXT NOT NULL,
    kind   TEXT NOT NULL,
    album  TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    paths  TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS listening (
    handle TEXT PRIMARY KEY,
    path   TEXT NOT NULL DEFAULT '',
    stars  INTEGER NOT NULL DEFAULT 0,
    plays  INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS files_by_folder ON files (folder);
CREATE INDEX IF NOT EXISTS sidecars_by_folder ON sidecars (folder);
CREATE INDEX IF NOT EXISTS sources_by_folder ON sources (folder);
CREATE INDEX IF NOT EXISTS issues_by_folder ON issues (folder);
"""

JOURNAL_MODE = "WAL"
BUSY_TIMEOUT_MS = 5000


class SqliteLibraryStore:
    """Stellody's library metadata, held in one SQLite file."""

    def __init__(self, database: str) -> None:
        self.database = database
        self._connection = sqlite3.connect(database)
        self._connection.row_factory = sqlite3.Row
        # SQLite refuses a connection used from a thread other than the one
        # that made it, so the scan opens its own against the same file. Write
        # ahead logging is what lets the two coexist: one writer and readers
        # that are not blocked by it. The busy timeout covers the moment the
        # scan commits a folder while the window stores a setting.
        # A constructor that raises leaves no object to close, so the handle
        # would be held until something collected it. On Windows that is a
        # file nobody can move: setting a damaged database aside was refused
        # by the very connection that had just failed to open it.
        try:
            self._connection.execute(f"PRAGMA journal_mode={JOURNAL_MODE}")
            self._connection.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
            self._connection.executescript(
                SCHEMA + override_rows.SCHEMA + album_edit_rows.SCHEMA
            )
            self._connection.commit()
            # Before anything reads a folder row: a database written
            # earlier is taken up to the current shape and numbered.
            database_schema.bring_up(self._connection)
            # A date written before the scan learned to reduce one still
            # carries its padding; an incremental scan will not revisit
            # the folder to correct it. Settled here rather than left waiting.
            stored_dates.clean(self._connection)
        except Exception:
            self._connection.close()
            raise

    def close(self) -> None:
        """Release the database handle."""
        self._connection.close()

    def radio_store(self) -> SqliteRadioStore:
        """Radio mode's tables over this connection, closed when this is."""
        return SqliteRadioStore.sharing(self._connection)

    def get_setting(self, key: str, default: str = "") -> str:
        """The stored value for a key; the default when it has never been set."""
        row = self._connection.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ).fetchone()
        return row["value"] if row is not None else default

    def set_setting(self, key: str, value: str) -> None:
        """Store a value against a key."""
        with self._connection:
            self._connection.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )

    def all_listening(self) -> Mapping[str, Listening]:
        """Every track anybody has rated or played, by its handle.

        The whole table at once, since it holds only the tracks somebody has
        actually touched: asking per track would ask once per drawn row.
        """
        rows = self._connection.execute(
            "SELECT handle, stars, plays FROM listening"
        ).fetchall()
        return {
            row["handle"]: Listening(stars=row["stars"], plays=row["plays"])
            for row in rows
        }

    def set_listening(self, handle: str, path: str, record: Listening) -> None:
        """Write one track's rating and play count; say so where it cannot be.

        SQLite's own error is named as the port's, since nothing above this
        layer can name SQLite: a read only file or a full disk otherwise
        reached the window as an error it had no way to tell from any other.
        """
        try:
            with self._connection:
                self._connection.execute(
                    "INSERT INTO listening (handle, path, stars, plays) "
                    "VALUES (?, ?, ?, ?) ON CONFLICT(handle) DO UPDATE SET "
                    "path = excluded.path, stars = excluded.stars, "
                    "plays = excluded.plays",
                    (handle, path, record.stars, record.plays),
                )
        except sqlite3.Error as error:
            raise ListeningUnwritable(str(error)) from error

    def all_overrides(self) -> tuple[Override, ...]:
        """Every correction a listener has accepted."""
        return override_rows.all_overrides(self._connection)

    def accept_overrides(self, accepted: tuple[Override, ...]) -> None:
        """Record corrections as accepted, replacing any already standing."""
        override_rows.accept(self._connection, accepted)

    def discard_overrides(self, unwanted: tuple[Override, ...]) -> None:
        """Take corrections back, so the automatic rules show through again."""
        override_rows.discard(self._connection, unwanted)

    def all_album_edits(self) -> tuple[AlbumEdit, ...]:
        """Everything a listener has stated about an album itself."""
        return album_edit_rows.all_album_edits(self._connection)

    def state_album_edits(self, stated: tuple[AlbumEdit, ...]) -> None:
        """Record what has been stated, replacing anything standing."""
        album_edit_rows.state(self._connection, stated)

    def discard_album_edits(self, unwanted: tuple[AlbumEdit, ...]) -> None:
        """Withdraw statements, so the tags name the album again."""
        album_edit_rows.discard(self._connection, unwanted)

    def file_signatures(self) -> Mapping[str, tuple[int, int]]:
        """Every present file against its recorded size and mtime."""
        rows = self._connection.execute(
            "SELECT path, size, mtime FROM files WHERE present = 1"
        )
        return {row["path"]: (row["size"], row["mtime"]) for row in rows}

    def load_folders(self) -> tuple[FolderRecord, ...]:
        """Every folder record the last scan could still find.

        A folder every one of whose files was marked absent is left out. It
        used to come back: a scan left it off the library it showed while a
        restart read it straight back out of this table, so the next rescan
        reported the same album gone again, for ever. Measured on
        2026-09-10 as two albums and five tracks on start against one album
        and three tracks after every rescan.

        Whole folders are the only case to handle. A folder the walk reaches
        is either reused whole or read again and saved afresh, which clears
        its rows first, so a file inside a reachable folder is never left
        marked absent; only a folder the walk no longer reaches at all is.

        A folder holding no file rows is kept. That is a folder of audio this
        build cannot decode, whose record exists to say so.
        """
        vanished = {
            row["folder"]
            for row in self._connection.execute(
                "SELECT folder FROM files GROUP BY folder HAVING MAX(present) = 0"
            )
        }
        folders = [
            row
            for row in self._connection.execute(
                "SELECT folder, art_path, has_embedded_art, derivation "
                "FROM folders ORDER BY folder"
            ).fetchall()
            if row["folder"] not in vanished
        ]
        return tuple(
            FolderRecord(
                folder=row["folder"],
                stats=folder_rows.stats_of(self._connection, row["folder"]),
                sources=folder_rows.sources_of(self._connection, row["folder"]),
                art_path=row["art_path"],
                has_embedded_art=bool(row["has_embedded_art"]),
                issues=folder_rows.issues_of(self._connection, row["folder"]),
                derivation=row["derivation"],
                sidecars=folder_rows.sidecars_of(self._connection, row["folder"]),
            )
            for row in folders
        )

    def save_folder(self, record: FolderRecord) -> None:
        """Replace one folder's record with a freshly scanned one."""
        with self._connection:
            self._clear_folder(record.folder)
            self._connection.execute(
                "INSERT INTO folders "
                "(folder, art_path, has_embedded_art, derivation) "
                "VALUES (?, ?, ?, ?)",
                (
                    record.folder,
                    record.art_path,
                    int(record.has_embedded_art),
                    record.derivation,
                ),
            )
            self._connection.executemany(
                "INSERT INTO files (path, folder, file_name, size, mtime, present) "
                "VALUES (?, ?, ?, ?, ?, 1)",
                [
                    (item.path, record.folder, item.file_name, item.size, item.mtime)
                    for item in record.stats
                ],
            )
            self._connection.executemany(
                "INSERT INTO sidecars (path, folder, file_name, size, mtime) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (item.path, record.folder, item.file_name, item.size, item.mtime)
                    for item in record.sidecars
                ],
            )
            self._connection.executemany(
                f"INSERT INTO sources (folder, {folder_rows.SOURCE_COLUMNS}) VALUES "
                "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    folder_rows.source_row(record.folder, source)
                    for source in record.sources
                ],
            )
            self._connection.executemany(
                "INSERT INTO issues (folder, kind, album, detail, paths) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (
                        record.folder,
                        str(issue.kind),
                        issue.album,
                        issue.detail,
                        folder_rows.join(issue.paths),
                    )
                    for issue in record.issues
                ],
            )

    def mark_absent(self, seen_paths: frozenset[str]) -> int:
        """Flag files no longer on disk. Their metadata is kept."""
        with self._connection:
            self._connection.execute(
                "CREATE TEMPORARY TABLE IF NOT EXISTS seen (path TEXT PRIMARY KEY)"
            )
            self._connection.execute("DELETE FROM seen")
            self._connection.executemany(
                "INSERT OR IGNORE INTO seen (path) VALUES (?)",
                [(path,) for path in seen_paths],
            )
            cursor = self._connection.execute(
                "UPDATE files SET present = 0 WHERE present = 1 "
                "AND path NOT IN (SELECT path FROM seen)"
            )
            missing = cursor.rowcount
            self._connection.execute(
                "UPDATE files SET present = 1 WHERE present = 0 "
                "AND path IN (SELECT path FROM seen)"
            )
        return max(missing, 0)

    def _clear_folder(self, folder: str) -> None:
        """Remove every row belonging to one folder."""
        for table in ("issues", "sources", "sidecars", "files", "folders"):
            self._connection.execute(f"DELETE FROM {table} WHERE folder = ?", (folder,))
