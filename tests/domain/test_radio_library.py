"""What Radio mode remembers, as pure rules (RADIO.md section 13)."""

from __future__ import annotations

import pytest

from stellody.domain.radio import Station, is_station_uuid
from stellody.domain.radio_library import (
    NO_INITIALS,
    OFFLINE_AFTER_FAILURES,
    Favourite,
    M3uEntry,
    Played,
    StationHealth,
    custom_identity,
    custom_station,
    initials,
    is_custom,
    m3u_entries,
    m3u_text,
    placed,
    recent,
)

STATION = Station(uuid="u1", name="Jazz FM", url="http://jazz.example/live")


class TestFavourites:
    def test_a_favourite_shows_its_own_name_until_renamed(self) -> None:
        favourite = Favourite(station=STATION, added_at=1.0, order=0)
        assert favourite.name == "Jazz FM"
        renamed = favourite.renamed("  My   jazz ")
        assert renamed.name == "My jazz"
        assert renamed.renamed("   ").name == "Jazz FM"


class TestHistory:
    def test_each_station_once_newest_first(self) -> None:
        plays = [Played("a", 1.0), Played("b", 3.0), Played("a", 5.0), Played("c", 2.0)]
        assert recent(plays) == ("a", "b", "c")

    def test_at_most_the_limit(self) -> None:
        plays = [Played(str(n), float(n)) for n in range(10)]
        assert recent(plays, limit=3) == ("9", "8", "7")


class TestHealth:
    """FR-R34."""

    def test_enough_failures_in_a_row_say_possibly_offline(self) -> None:
        health = StationHealth()
        for at in range(OFFLINE_AFTER_FAILURES - 1):
            health = health.failed(float(at))
        assert not health.may_be_offline
        health = health.failed(9.0)
        assert health.may_be_offline
        assert health.last_failure_at == 9.0

    def test_a_play_that_starts_clears_the_count(self) -> None:
        assert StationHealth(failures=5).started() == StationHealth()


class TestCustomStations:
    def test_a_listener_s_station_is_never_in_the_directory_s_form(self) -> None:
        station = custom_station(7, "  My   stream ", " https://me.example/s ")
        assert station == Station(
            uuid=custom_identity(7), name="My stream", url="https://me.example/s"
        )
        assert is_custom(station.uuid)
        assert not is_station_uuid(station.uuid)

    def test_a_station_without_a_name_is_named_by_its_address(self) -> None:
        assert custom_station(1, " ", "http://x.example/").name == "http://x.example/"

    def test_a_station_without_an_http_address_is_refused(self) -> None:
        with pytest.raises(ValueError):
            custom_station(1, "Odd", "file:///etc/hosts")


class TestM3u:
    """FR-R35."""

    def test_written_entries_read_back_the_same(self) -> None:
        entries = (
            M3uEntry("Jazz  FM", "http://jazz.example/live"),
            M3uEntry("Talk, Live", "https://talk.example/s"),
        )
        text = m3u_text(entries)
        assert text.startswith("#EXTM3U\n#EXTINF:-1,Jazz FM\n")
        assert m3u_entries(text) == (
            M3uEntry("Jazz FM", "http://jazz.example/live"),
            M3uEntry("Talk, Live", "https://talk.example/s"),
        )

    def test_an_entry_without_a_title_is_named_by_its_address(self) -> None:
        text = "#EXTM3U\n# a comment\n\nhttp://a.example/\n#EXTINF:-1,B\nftp://b/\n"
        assert m3u_entries(text) == (
            M3uEntry("http://a.example/", "http://a.example/"),
        )

    def test_a_title_belongs_only_to_the_entry_after_it(self) -> None:
        text = "#EXTINF:-1,Gone\nftp://x/\nhttp://y.example/\n"
        assert m3u_entries(text) == (
            M3uEntry("http://y.example/", "http://y.example/"),
        )


class TestInitials:
    """FR-R37."""

    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            ("Jazz FM", "JF"),
            ("bbc radio one", "BR"),
            ("Kiss", "K"),
            ("1Live", "1"),
            ("-- ++", NO_INITIALS),
            ("", NO_INITIALS),
        ],
    )
    def test_initials(self, name: str, expected: str) -> None:
        assert initials(name) == expected


class TestPlaced:
    """FR-R61: a station dropped before a row lands there."""

    @pytest.mark.parametrize(
        ("uuid", "row", "expected"),
        [
            ("d", 1, ("a", "d", "b", "c")),
            ("d", 9, ("a", "b", "c", "d")),
            ("c", 0, ("c", "a", "b")),
            ("a", 2, ("b", "a", "c")),
            ("a", 3, ("b", "c", "a")),
            ("b", 1, ("a", "b", "c")),
        ],
    )
    def test_placed(self, uuid: str, row: int, expected: tuple[str, ...]) -> None:
        assert placed(("a", "b", "c"), uuid, row) == expected
