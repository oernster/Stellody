"""What the station view says about the station playing (RADIO.md FR-R80)."""

from __future__ import annotations

from stellody.domain.radio import Station
from stellody.domain.streaming import NowPlaying, now_playing_from
from stellody.ui.station_words import StationDetails, station_details

HOMEPAGE = "https://jazz.example/"
JAZZ = Station(
    uuid="96062a7b-0601-11e8-ae97-52543be04c81",
    name="Jazz FM",
    url="http://jazz.example/s.pls",
    homepage=HOMEPAGE,
    country="The United Kingdom Of Great Britain And Northern Ireland",
    countrycode="GB",
    language="english",
    tags=("jazz", "smooth jazz"),
    codec="MP3",
    bitrate=128,
)


def test_the_worked_example_reads_as_ruled() -> None:
    said = now_playing_from("Some Artist - Night Train")
    assert station_details(JAZZ, said) == StationDetails(
        lines=(
            "Jazz FM",
            "Night Train, Some Artist",
            "United Kingdom, English",
            "Jazz, Smooth jazz",
            "MP3, 128 kbps",
        ),
        homepage=HOMEPAGE,
    )


def test_a_listener_s_own_station_shows_its_name_alone() -> None:
    mine = Station(uuid="custom-1", name="My stream", url="https://me.example/s")
    assert station_details(mine, None) == StationDetails(lines=("My stream",))


def test_a_title_with_no_artist_is_said_as_sent() -> None:
    lines = station_details(JAZZ, NowPlaying(text="News at ten")).lines
    assert lines[1] == "News at ten"


def test_a_country_the_flags_do_not_name_keeps_the_directory_s_name() -> None:
    elsewhere = Station(
        uuid="u", name="Kultur", url="http://k/", country="Austria", countrycode="AT"
    )
    assert station_details(elsewhere, None).lines == ("Kultur", "Austria")


def test_a_bitrate_left_unstated_is_not_said() -> None:
    plain = Station(uuid="u", name="Plain", url="http://p/", codec="AAC")
    assert station_details(plain, None).lines == ("Plain", "AAC")
