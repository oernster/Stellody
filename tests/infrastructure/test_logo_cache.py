"""Station logos fetched once and kept on disk (RADIO.md FR-R36).

The fetch is a hand-written fake answering with picture bytes made here; the
records are the real radio tables in a temporary database. Requires the
session's QApplication for Qt's image codecs.
"""

from __future__ import annotations

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QColor, QImage

from stellody.domain.radio import Station
from stellody.infrastructure.logo_cache import (
    HELD,
    LOGO_EDGE_PX,
    MIN_LOGO_PX,
    REFUSED,
    LogoCache,
)
from stellody.infrastructure.radio_rows import SqliteRadioStore
from stellody.infrastructure.station_stream import StationStreamError

FAVICON = "https://jazz.example/logo.png"
STATION = Station(uuid="u1", name="Jazz", url="http://jazz.example/", favicon=FAVICON)
BIG = LOGO_EDGE_PX * 2


def png(width: int, height: int) -> bytes:
    """A PNG of one colour, the size asked."""
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(QColor("steelblue"))
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(data.data())


class Fetch:
    """Answers with what it was given, counting asks; raises if told to."""

    def __init__(self, answer) -> None:
        self.answer = answer
        self.asked: list[str] = []

    def __call__(self, address: str) -> bytes:
        self.asked.append(address)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def cache(tmp_path, fetch) -> tuple[LogoCache, SqliteRadioStore]:
    records = SqliteRadioStore(str(tmp_path / "library.sqlite3"))
    folder = tmp_path / "radio-logos"
    folder.mkdir()
    return LogoCache(fetch, records, folder, clock=lambda: 5.0), records


def test_a_logo_is_fetched_once_scaled_and_kept(tmp_path, application) -> None:
    fetch = Fetch(png(BIG, BIG // 2))
    logos, records = cache(tmp_path, fetch)
    try:
        path = logos.logo(STATION)
        assert path is not None and path.is_file()
        kept = QImage(str(path))
        assert (kept.width(), kept.height()) == (LOGO_EDGE_PX, LOGO_EDGE_PX // 2)
        assert logos.logo(STATION) == path
        assert fetch.asked == [FAVICON]
        assert records.logo(STATION.uuid) == (str(path), HELD)
        assert not list(path.parent.glob("*.writing"))
    finally:
        records.close()


def test_a_logo_too_small_to_show_is_refused_and_not_asked_again(
    tmp_path, application
) -> None:
    fetch = Fetch(png(MIN_LOGO_PX - 1, MIN_LOGO_PX))
    logos, records = cache(tmp_path, fetch)
    try:
        assert logos.logo(STATION) is None
        assert logos.logo(STATION) is None
        assert fetch.asked == [FAVICON]
        assert records.logo(STATION.uuid) == ("", REFUSED)
    finally:
        records.close()


def test_something_that_is_not_a_picture_is_refused(tmp_path, application) -> None:
    logos, records = cache(tmp_path, Fetch(b"<html>not a picture</html>"))
    try:
        assert logos.logo(STATION) is None
    finally:
        records.close()


def test_a_fetch_that_fails_is_refused(tmp_path, application) -> None:
    logos, records = cache(tmp_path, Fetch(StationStreamError("unreached")))
    try:
        assert logos.logo(STATION) is None
        assert records.logo(STATION.uuid) == ("", REFUSED)
    finally:
        records.close()


def test_a_station_with_no_favicon_asks_nothing(tmp_path, application) -> None:
    fetch = Fetch(png(BIG, BIG))
    logos, records = cache(tmp_path, fetch)
    try:
        assert logos.logo(Station(uuid="u2", name="Bare", url="http://b/")) is None
        assert fetch.asked == []
    finally:
        records.close()


def test_a_kept_logo_that_has_gone_is_fetched_again(tmp_path, application) -> None:
    fetch = Fetch(png(BIG, BIG))
    logos, records = cache(tmp_path, fetch)
    try:
        logos.logo(STATION).unlink()
        assert logos.logo(STATION) is not None
        assert len(fetch.asked) == 2
    finally:
        records.close()
