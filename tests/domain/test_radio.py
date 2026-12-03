"""The radio directory's pure rules (RADIO.md section 11).

Every answer here stands in for one from the internet, so each test hands over
the shapes a careless service could send as well as the one it should.
"""

from __future__ import annotations

import pytest

from stellody.domain.radio import (
    FALLBACK_MIRRORS,
    MIRROR_FAMILY,
    PAGE_SIZE,
    DirectoryAnswer,
    Facet,
    FacetKind,
    StationOrder,
    StationQuery,
    answer_from,
    facet_path,
    facets_from,
    in_mirror_family,
    is_station_uuid,
    mirrors_from_servers,
    mirrors_named,
    station_from,
    stations_from,
)

UUID = "96062a7b-0601-11e8-ae97-52543be04c81"


def _entry(**fields: object) -> dict[str, object]:
    """A directory entry as the search answers one, overridden per test."""
    entry: dict[str, object] = {
        "stationuuid": UUID,
        "name": "  Jazz FM  ",
        "url": "http://example.com/stream.pls",
        "url_resolved": "https://example.com/stream.mp3",
        "homepage": "https://example.com/",
        "favicon": "https://example.com/logo.png",
        "country": "The United Kingdom",
        "countrycode": "gb",
        "language": "english",
        "tags": "jazz, smooth jazz,,  ",
        "codec": "MP3",
        "bitrate": 128,
        "hls": 0,
        "votes": 12,
        "clickcount": 340,
    }
    entry.update(fields)
    return entry


class TestReadingAStation:
    """FR-R10: what is kept of an entry and what is refused."""

    def test_every_field_is_read_and_trimmed(self) -> None:
        station = station_from(_entry())
        assert station is not None
        assert station.name == "Jazz FM"
        assert station.countrycode == "GB"
        assert station.tags == ("jazz", "smooth jazz")
        assert (station.bitrate, station.votes, station.clicks) == (128, 12, 340)
        assert station.hls is False

    def test_the_resolved_address_is_played_first(self) -> None:
        station = station_from(_entry())
        assert station is not None
        assert station.stream_url == "https://example.com/stream.mp3"

    def test_the_plain_address_is_played_without_a_resolved_one(self) -> None:
        station = station_from(_entry(url_resolved=""))
        assert station is not None
        assert station.stream_url == "http://example.com/stream.pls"

    def test_a_resolved_address_alone_stands_in_for_the_plain_one(self) -> None:
        station = station_from(_entry(url="ftp://example.com/x"))
        assert station is not None
        assert station.url == "https://example.com/stream.mp3"

    def test_a_resolved_address_of_another_scheme_is_set_aside(self) -> None:
        station = station_from(_entry(url_resolved="rtsp://example.com/x"))
        assert station is not None
        assert station.stream_url == "http://example.com/stream.pls"

    def test_the_hls_flag_is_read(self) -> None:
        station = station_from(_entry(hls=1))
        assert station is not None and station.hls is True

    @pytest.mark.parametrize(
        "fields",
        [
            {"stationuuid": "not-a-uuid"},
            {"stationuuid": 7},
            {"name": "   "},
            {"url": "", "url_resolved": ""},
            {"url": "file:///etc/passwd", "url_resolved": "javascript:x"},
        ],
    )
    def test_an_entry_that_could_never_play_is_dropped(self, fields) -> None:
        assert station_from(_entry(**fields)) is None

    @pytest.mark.parametrize("value", [-5, "128", True, None, 1.5])
    def test_a_count_that_is_not_a_whole_number_reads_as_nought(self, value) -> None:
        station = station_from(_entry(bitrate=value))
        assert station is not None and station.bitrate == 0

    def test_something_other_than_an_entry_is_dropped(self) -> None:
        assert station_from(["not", "a", "mapping"]) is None

    def test_a_search_answer_keeps_the_playable_entries_in_order(self) -> None:
        other = "11111111-2222-3333-4444-555555555555"
        found = stations_from(
            [_entry(), {"junk": True}, _entry(stationuuid=other, name="Two")]
        )
        assert [station.name for station in found] == ["Jazz FM", "Two"]

    def test_a_search_answer_that_is_not_a_list_holds_nothing(self) -> None:
        assert stations_from({"error": "busy"}) == ()


class TestTheQuery:
    """FR-R9: what a search asks the directory."""

    def test_an_empty_query_asks_for_popular_working_stations(self) -> None:
        assert StationQuery().parameters() == (
            ("order", "clickcount"),
            ("reverse", "true"),
            ("hidebroken", "true"),
            ("limit", str(PAGE_SIZE)),
            ("offset", "0"),
        )

    def test_every_field_asked_is_sent_trimmed(self) -> None:
        query = StationQuery(
            name=" jazz ",
            countrycode="gb",
            language="english",
            tags=("jazz", " ", "soul "),
            codec="AAC",
            bitrate_min=128,
            order=StationOrder.NAME,
            reverse=False,
            hide_broken=False,
            offset=PAGE_SIZE,
        )
        assert query.parameters() == (
            ("name", "jazz"),
            ("countrycode", "GB"),
            ("language", "english"),
            ("tagList", "jazz,soul"),
            ("codec", "AAC"),
            ("bitrateMin", "128"),
            ("order", "name"),
            ("reverse", "false"),
            ("hidebroken", "false"),
            ("limit", str(PAGE_SIZE)),
            ("offset", str(PAGE_SIZE)),
        )

    def test_the_next_page_starts_a_page_further_on(self) -> None:
        query = StationQuery(name="jazz")
        assert query.next_page() == StationQuery(name="jazz", offset=PAGE_SIZE)

    @pytest.mark.parametrize("fields", [{"offset": -1}, {"bitrate_min": -1}])
    def test_a_negative_offset_or_bitrate_is_refused(self, fields) -> None:
        with pytest.raises(ValueError):
            StationQuery(**fields)

    def test_equal_queries_are_one_key(self) -> None:
        assert {StationQuery(name="a"), StationQuery(name="a")} == {
            StationQuery(name="a")
        }


class TestFacets:
    """FR-R12: the lists a search can be narrowed by."""

    def test_each_kind_has_its_own_path(self) -> None:
        assert facet_path(FacetKind.COUNTRIES) == "/json/countries"
        assert facet_path(FacetKind.CODECS) == "/json/codecs"

    def test_names_counts_and_codes_are_read(self) -> None:
        found = facets_from(
            [
                {"name": "Germany", "iso_3166_1": "de", "stationcount": 9},
                {"name": "jazz", "stationcount": 4},
                {"name": "", "stationcount": 1},
                "junk",
            ]
        )
        assert found == (
            Facet(name="Germany", stations=9, code="DE"),
            Facet(name="jazz", stations=4),
        )

    def test_an_answer_that_is_not_a_list_holds_nothing(self) -> None:
        assert facets_from(None) == ()


class TestMirrors:
    """FR-R1 to FR-R3: which hosts are the directory's own."""

    def test_only_hosts_inside_the_family_are_mirrors(self) -> None:
        assert in_mirror_family(f"de1.{MIRROR_FAMILY}.")
        assert not in_mirror_family(MIRROR_FAMILY)
        assert not in_mirror_family(f"evil{MIRROR_FAMILY}")
        assert not in_mirror_family("example.com")

    def test_named_mirrors_are_kept_once_in_order(self) -> None:
        named = mirrors_named(
            [f"DE1.{MIRROR_FAMILY}.", "example.com", f"de1.{MIRROR_FAMILY}"]
        )
        assert named == (f"de1.{MIRROR_FAMILY}",)

    def test_a_server_list_names_each_mirror_once(self) -> None:
        listed = mirrors_from_servers(
            [
                {"ip": "1.2.3.4", "name": f"de1.{MIRROR_FAMILY}"},
                {"ip": "::1", "name": f"de1.{MIRROR_FAMILY}"},
                {"ip": "5.6.7.8", "name": f"fi1.{MIRROR_FAMILY}"},
                "junk",
            ]
        )
        assert listed == (f"de1.{MIRROR_FAMILY}", f"fi1.{MIRROR_FAMILY}")

    def test_a_server_list_that_is_not_a_list_names_none(self) -> None:
        assert mirrors_from_servers({"name": "x"}) == ()

    def test_the_built_in_mirrors_are_inside_the_family(self) -> None:
        assert FALLBACK_MIRRORS
        assert all(in_mirror_family(host) for host in FALLBACK_MIRRORS)

    def test_an_identity_is_a_uuid_in_either_case(self) -> None:
        assert is_station_uuid(UUID)
        assert is_station_uuid(UUID.upper())
        assert not is_station_uuid(f"{UUID}/../x")


class TestDirectoryAnswer:
    """FR-R13: the directory's answer to a counted play."""

    def test_an_accepted_call_carries_its_message(self) -> None:
        assert answer_from({"ok": True, "message": "counted"}) == DirectoryAnswer(
            accepted=True, message="counted"
        )

    def test_a_refusal_carries_its_message(self) -> None:
        answer = answer_from({"ok": False, "message": "too often"})
        assert answer == DirectoryAnswer(accepted=False, message="too often")

    def test_only_true_itself_is_acceptance(self) -> None:
        assert answer_from({"ok": "true"}).accepted is False

    def test_something_other_than_an_answer_is_a_refusal(self) -> None:
        assert answer_from([]) == DirectoryAnswer(accepted=False, message="")
