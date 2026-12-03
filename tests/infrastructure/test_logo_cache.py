"""Station logos fetched once and kept on disk (RADIO.md FR-R36, FR-R81).

The fetch and the homepage's pictures are hand-written fakes answering with
picture bytes made here; the records are the real radio tables in a temporary
database. Requires the session's QApplication for Qt's image codecs.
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
    UNFOUND,
    LogoCache,
)
from stellody.infrastructure.radio_rows import SqliteRadioStore
from stellody.infrastructure.station_stream import StationStreamError

FAVICON = "https://jazz.example/logo.png"
HOMEPAGE = "https://jazz.example/"
TOUCH = "https://jazz.example/touch.png"
SHARED = "https://jazz.example/share.jpg"
STATION = Station(uuid="u1", name="Jazz", url="http://jazz.example/", favicon=FAVICON)
WITH_HOMEPAGE = Station(
    uuid="u3",
    name="Jazz",
    url="http://jazz.example/",
    favicon=FAVICON,
    homepage=HOMEPAGE,
)
BIG = LOGO_EDGE_PX * 2
TOO_SMALL = MIN_LOGO_PX - 1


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
    """Answers each address as told, counting asks; an address not told fails."""

    def __init__(self, answers: dict[str, bytes | Exception]) -> None:
        self.answers = answers
        self.asked: list[str] = []

    def __call__(self, address: str) -> bytes:
        self.asked.append(address)
        answer = self.answers.get(address, StationStreamError("not found"))
        if isinstance(answer, Exception):
            raise answer
        return answer


class Find:
    """A homepage's pictures as told, counting asks; raises if told to."""

    def __init__(self, answer: tuple[str, ...] | Exception = ()) -> None:
        self.answer = answer
        self.asked: list[str] = []

    def __call__(self, homepage: str) -> tuple[str, ...]:
        self.asked.append(homepage)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def cache(tmp_path, fetch, find=None) -> tuple[LogoCache, SqliteRadioStore]:
    records = SqliteRadioStore(str(tmp_path / "library.sqlite3"))
    folder = tmp_path / "radio-logos"
    folder.mkdir()
    logos = LogoCache(fetch, find or Find(), records, folder, clock=lambda: 5.0)
    return logos, records


def test_a_logo_is_fetched_once_scaled_and_kept(tmp_path, application) -> None:
    fetch = Fetch({FAVICON: png(BIG, BIG // 2)})
    find = Find((TOUCH,))
    logos, records = cache(tmp_path, fetch, find)
    try:
        path = logos.logo(WITH_HOMEPAGE)
        assert path is not None and path.is_file()
        kept = QImage(str(path))
        assert (kept.width(), kept.height()) == (LOGO_EDGE_PX, LOGO_EDGE_PX // 2)
        assert logos.logo(WITH_HOMEPAGE) == path
        assert fetch.asked == [FAVICON]
        assert find.asked == []
        assert records.logo(WITH_HOMEPAGE.uuid) == (str(path), HELD)
        assert not list(path.parent.glob("*.writing"))
    finally:
        records.close()


def test_a_logo_too_small_to_show_is_unfound_and_not_asked_again(
    tmp_path, application
) -> None:
    fetch = Fetch({FAVICON: png(TOO_SMALL, MIN_LOGO_PX)})
    logos, records = cache(tmp_path, fetch)
    try:
        assert logos.logo(STATION) is None
        assert logos.logo(STATION) is None
        assert fetch.asked == [FAVICON]
        assert records.logo(STATION.uuid) == ("", UNFOUND)
    finally:
        records.close()


def test_something_that_is_not_a_picture_is_refused(tmp_path, application) -> None:
    logos, records = cache(tmp_path, Fetch({FAVICON: b"<html>not a picture</html>"}))
    try:
        assert logos.logo(STATION) is None
    finally:
        records.close()


def test_a_fetch_that_fails_is_unfound(tmp_path, application) -> None:
    logos, records = cache(tmp_path, Fetch({FAVICON: StationStreamError("unreached")}))
    try:
        assert logos.logo(STATION) is None
        assert records.logo(STATION.uuid) == ("", UNFOUND)
    finally:
        records.close()


def test_a_station_with_no_favicon_or_homepage_asks_nothing(
    tmp_path, application
) -> None:
    fetch, find = Fetch({}), Find((TOUCH,))
    logos, records = cache(tmp_path, fetch, find)
    try:
        assert logos.logo(Station(uuid="u2", name="Bare", url="http://b/")) is None
        assert fetch.asked == [] and find.asked == []
    finally:
        records.close()


def test_a_kept_logo_that_has_gone_is_fetched_again(tmp_path, application) -> None:
    fetch = Fetch({FAVICON: png(BIG, BIG)})
    logos, records = cache(tmp_path, fetch)
    try:
        logos.logo(STATION).unlink()
        assert logos.logo(STATION) is not None
        assert len(fetch.asked) == 2
    finally:
        records.close()


class TestTheHomepage:
    """FR-R81: where the favicon gives nothing, the homepage's pictures in turn."""

    def test_its_first_picture_worth_showing_is_kept(
        self, tmp_path, application
    ) -> None:
        fetch = Fetch(
            {
                FAVICON: StationStreamError("gone"),
                TOUCH: png(TOO_SMALL, TOO_SMALL),
                SHARED: png(BIG, BIG),
            }
        )
        find = Find((TOUCH, SHARED, "https://jazz.example/never.png"))
        logos, records = cache(tmp_path, fetch, find)
        try:
            path = logos.logo(WITH_HOMEPAGE)
            assert path is not None and path.is_file()
            assert find.asked == [HOMEPAGE]
            assert fetch.asked == [FAVICON, TOUCH, SHARED]
            assert records.logo(WITH_HOMEPAGE.uuid) == (str(path), HELD)
        finally:
            records.close()

    def test_a_station_with_no_favicon_asks_its_homepage(
        self, tmp_path, application
    ) -> None:
        bare = Station(uuid="u4", name="Bare", url="http://b/", homepage=HOMEPAGE)
        fetch, find = Fetch({TOUCH: png(BIG, BIG)}), Find((TOUCH,))
        logos, records = cache(tmp_path, fetch, find)
        try:
            assert logos.logo(bare) is not None
            assert fetch.asked == [TOUCH]
        finally:
            records.close()

    def test_nothing_worth_showing_is_unfound_and_not_asked_again(
        self, tmp_path, application
    ) -> None:
        fetch = Fetch({FAVICON: png(TOO_SMALL, TOO_SMALL)})
        find = Find((TOUCH,))
        logos, records = cache(tmp_path, fetch, find)
        try:
            assert logos.logo(WITH_HOMEPAGE) is None
            assert logos.logo(WITH_HOMEPAGE) is None
            assert find.asked == [HOMEPAGE]
            assert fetch.asked == [FAVICON, TOUCH]
            assert records.logo(WITH_HOMEPAGE.uuid) == ("", UNFOUND)
        finally:
            records.close()

    def test_a_homepage_that_cannot_be_read_is_unfound(
        self, tmp_path, application
    ) -> None:
        find = Find(StationStreamError("not a page"))
        logos, records = cache(tmp_path, Fetch({}), find)
        try:
            assert logos.logo(WITH_HOMEPAGE) is None
            assert records.logo(WITH_HOMEPAGE.uuid) == ("", UNFOUND)
        finally:
            records.close()

    def test_a_station_refused_before_asks_its_homepage_alone(
        self, tmp_path, application
    ) -> None:
        """Earlier releases recorded the favicon refused; it is not asked again."""
        fetch, find = Fetch({TOUCH: png(BIG, BIG)}), Find((TOUCH,))
        logos, records = cache(tmp_path, fetch, find)
        try:
            records.set_logo(WITH_HOMEPAGE.uuid, FAVICON, "", 1.0, REFUSED)
            assert logos.logo(WITH_HOMEPAGE) is not None
            assert fetch.asked == [TOUCH]
        finally:
            records.close()
