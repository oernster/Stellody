"""Opening a station's stream against a loopback station (RADIO.md section 12).

Every stream is encoded at test time (invariant 21) and served from
127.0.0.1 by `station_support.Station`, so nothing leaves the machine.
"""

from __future__ import annotations

import numpy as np
import pytest
from station_support import FOUND, Route, Station, icy_block, with_icy
from widened_support import RATE, write_hls, write_mp3

from stellody.domain.station_icons import MOST_TRIED, WELL_KNOWN
from stellody.domain.streaming import PLAYLIST_CAP_BYTES
from stellody.infrastructure.courtesy import USER_AGENT
from stellody.infrastructure.station_stream import (
    StationStreamError,
    connect,
    fetch_logo,
    homepage_icons,
)

LOGO_BYTES = b"\x89PNG\r\n\x1a\n not checked here"
LOGO_CAP = 1024
PAGE_CAP = 4096
HTML = "text/html"

# Small enough that a one second stream carries several metadata blocks.
ICY_INTERVAL = 4000
STEREO = 2
MPEG = "audio/mpeg"
PLS_TYPE = "audio/x-scpls"
M3U_TYPE = "audio/x-mpegurl"
HLS_TYPE = "application/vnd.apple.mpegurl"


@pytest.fixture(scope="module")
def mp3(tmp_path_factory) -> bytes:
    """One second of the fixture tone as MP3, encoded once for the module."""
    path = tmp_path_factory.mktemp("stations") / "tone.mp3"
    return write_mp3(path).read_bytes()


@pytest.fixture
def station():
    """A loopback station, closed after the test."""
    made = Station()
    yield made
    made.close()


def _decoded(address: str, heard=None) -> np.ndarray:
    """Every frame a connection decodes, as one array."""
    stream = connect(address, heard or (lambda _title: None))
    try:
        assert stream.channels == STEREO
        assert stream.sample_rate == RATE
        return np.concatenate(list(stream))
    finally:
        stream.close()


class TestResolving:
    """FR-R17, FR-R18 and FR-R28."""

    def test_a_plain_stream_plays(self, station, mp3) -> None:
        station.routes["/live.mp3"] = Route(body=mp3)
        decoded = _decoded(station.url("/live.mp3"))
        assert decoded.dtype == np.float32
        assert decoded.shape[0] >= RATE

    def test_what_is_sent_is_the_agent_and_the_metadata_request(
        self, station, mp3
    ) -> None:
        station.routes["/live.mp3"] = Route(body=mp3)
        _decoded(station.url("/live.mp3"))
        _path, headers = station.requests[0]
        # Names compared without case, as HTTP compares them: urllib sends
        # this one as `Icy-metadata`.
        named = {name.lower(): value for name, value in headers.items()}
        assert named["user-agent"] == USER_AGENT
        assert named["icy-metadata"] == "1"

    def test_a_pls_wrapper_plays_its_first_working_entry(self, station, mp3) -> None:
        station.routes["/live.mp3"] = Route(body=mp3)
        station.routes["/s.pls"] = Route(
            body=(
                "[playlist]\n"
                f"File1={station.url('/gone.mp3')}\n"
                f"File2={station.url('/live.mp3')}\n"
            ).encode(),
            content_type=PLS_TYPE,
        )
        _decoded(station.url("/s.pls"))
        assert station.paths() == ["/s.pls", "/gone.mp3", "/live.mp3"]

    def test_an_m3u_entry_is_read_against_the_playlist_address(
        self, station, mp3
    ) -> None:
        station.routes["/radio/live.mp3"] = Route(body=mp3)
        station.routes["/radio/s.m3u"] = Route(
            body=b"#EXTM3U\n#EXTINF:-1,Live\nlive.mp3\n", content_type=M3U_TYPE
        )
        _decoded(station.url("/radio/s.m3u"))
        assert station.paths()[-1] == "/radio/live.mp3"

    def test_hls_is_decoded(self, station, tmp_path) -> None:
        playlist = write_hls(tmp_path / "live.m3u8")
        for part in sorted(tmp_path.iterdir()):
            kind = HLS_TYPE if part.suffix == ".m3u8" else "video/mp2t"
            station.routes[f"/hls/{part.name}"] = Route(
                body=part.read_bytes(), content_type=kind
            )
        decoded = _decoded(station.url(f"/hls/{playlist.name}"))
        assert decoded.shape[0] >= RATE
        segments = [h for p, h in station.requests if p.endswith(".ts")]
        assert segments
        assert all(headers["User-Agent"] == USER_AGENT for headers in segments)

    def test_a_redirect_to_http_is_followed(self, station, mp3) -> None:
        station.routes["/live.mp3"] = Route(body=mp3)
        station.routes["/go"] = Route(status=FOUND, location=station.url("/live.mp3"))
        _decoded(station.url("/go"))

    def test_a_redirect_to_another_scheme_is_refused(self, station) -> None:
        station.routes["/go"] = Route(status=FOUND, location="ftp://example.com/x")
        with pytest.raises(StationStreamError):
            connect(station.url("/go"), lambda _title: None)

    def test_an_address_of_another_scheme_is_refused_unasked(self) -> None:
        with pytest.raises(StationStreamError, match="not an http"):
            connect("file:///etc/hosts", lambda _title: None)

    def test_a_playlist_pointing_at_itself_is_refused(self, station) -> None:
        station.routes["/s.pls"] = Route(
            body=f"[playlist]\nFile1={station.url('/s.pls')}\n".encode(),
            content_type=PLS_TYPE,
        )
        with pytest.raises(StationStreamError):
            connect(station.url("/s.pls"), lambda _title: None)

    def test_a_playlist_larger_than_any_real_one_is_refused(self, station) -> None:
        station.routes["/s.m3u"] = Route(
            body=b"#" * (PLAYLIST_CAP_BYTES + 1), content_type=M3U_TYPE
        )
        with pytest.raises(StationStreamError, match="larger"):
            connect(station.url("/s.m3u"), lambda _title: None)

    def test_a_missing_station_is_one_error(self, station) -> None:
        with pytest.raises(StationStreamError):
            connect(station.url("/nothing"), lambda _title: None)

    def test_something_that_is_not_sound_is_one_error(self, station) -> None:
        station.routes["/page"] = Route(body=b"<html></html>", content_type="text/html")
        with pytest.raises(StationStreamError):
            connect(station.url("/page"), lambda _title: None)


class TestTitles:
    """FR-R23: every title seen; the audio untouched by the blocks."""

    def test_metadata_is_lifted_out_of_the_audio_exactly(self, station, mp3) -> None:
        station.routes["/plain.mp3"] = Route(body=mp3)
        station.routes["/icy.mp3"] = Route(
            body=with_icy(mp3, ICY_INTERVAL, ["A - One", "B - Two"]),
            headers={"icy-metaint": str(ICY_INTERVAL)},
        )
        heard: list[str] = []
        with_blocks = _decoded(station.url("/icy.mp3"), heard.append)
        np.testing.assert_array_equal(with_blocks, _decoded(station.url("/plain.mp3")))
        assert heard == ["A - One", "B - Two"]

    def test_an_empty_block_says_nothing_and_changes_nothing(
        self, station, mp3
    ) -> None:
        empty = bytearray()
        for start in range(0, len(mp3), ICY_INTERVAL):
            chunk = mp3[start : start + ICY_INTERVAL]
            empty += chunk + (b"\0" if len(chunk) == ICY_INTERVAL else b"")
        station.routes["/plain.mp3"] = Route(body=mp3)
        station.routes["/quiet.mp3"] = Route(
            body=bytes(empty), headers={"icy-metaint": str(ICY_INTERVAL)}
        )
        heard: list[str] = []
        quiet = _decoded(station.url("/quiet.mp3"), heard.append)
        np.testing.assert_array_equal(quiet, _decoded(station.url("/plain.mp3")))
        assert heard == []

    def test_a_malformed_interval_is_read_as_none(self, station, mp3) -> None:
        station.routes["/live.mp3"] = Route(body=mp3, headers={"icy-metaint": "lots"})
        _decoded(station.url("/live.mp3"))

    def test_a_stream_ending_inside_a_block_ends_cleanly(self, station, mp3) -> None:
        cut = mp3[:ICY_INTERVAL] + icy_block("Only")[:3]
        station.routes["/cut.mp3"] = Route(
            body=cut, headers={"icy-metaint": str(ICY_INTERVAL)}
        )
        stream = connect(station.url("/cut.mp3"), lambda _title: None)
        try:
            for _block in stream:
                pass
        finally:
            stream.close()


class TestLogos:
    """FR-R36: a picture, within the cap, asked without ICY metadata."""

    def test_a_picture_is_fetched_as_it_is(self, station) -> None:
        station.routes["/logo.png"] = Route(body=LOGO_BYTES, content_type="image/png")
        assert fetch_logo(station.url("/logo.png"), LOGO_CAP) == LOGO_BYTES
        _path, headers = station.requests[0]
        named = {name.lower(): value for name, value in headers.items()}
        assert named["user-agent"] == USER_AGENT
        assert "icy-metadata" not in named

    def test_something_that_is_not_a_picture_is_refused(self, station) -> None:
        station.routes["/logo"] = Route(body=b"<html/>", content_type="text/html")
        with pytest.raises(StationStreamError, match="not a picture"):
            fetch_logo(station.url("/logo"), LOGO_CAP)

    def test_a_picture_past_the_cap_is_refused(self, station) -> None:
        station.routes["/big.png"] = Route(
            body=b"x" * (LOGO_CAP + 1), content_type="image/png"
        )
        with pytest.raises(StationStreamError, match="larger"):
            fetch_logo(station.url("/big.png"), LOGO_CAP)

    def test_an_address_of_another_scheme_is_refused_unasked(self) -> None:
        with pytest.raises(StationStreamError):
            fetch_logo("ftp://x.example/logo.png", LOGO_CAP)


class TestHomepages:
    """FR-R81: a homepage's pictures, resolved where the page was found."""

    def test_its_pictures_are_resolved_against_it(self, station) -> None:
        page = (
            b'<link rel="icon" href="/i.png"><meta property="og:image" content="s.jpg">'
        )
        station.routes["/home/"] = Route(body=page, content_type=HTML)
        found = homepage_icons(station.url("/home/"), PAGE_CAP)
        assert found == (
            station.url("/i.png"),
            *(station.url(path) for path in WELL_KNOWN),
            station.url("/home/s.jpg"),
        )
        _path, headers = station.requests[0]
        named = {name.lower(): value for name, value in headers.items()}
        assert named["user-agent"] == USER_AGENT
        assert "icy-metadata" not in named

    def test_something_that_is_not_a_page_is_refused(self, station) -> None:
        station.routes["/"] = Route(body=b"x", content_type="image/png")
        with pytest.raises(StationStreamError, match="not a page"):
            homepage_icons(station.url("/"), PAGE_CAP)

    def test_a_moved_page_resolves_where_it_was_found(self, station) -> None:
        station.routes["/old"] = Route(status=FOUND, location=station.url("/new/"))
        station.routes["/new/"] = Route(
            body=b'<link rel="icon" href="i.png">', content_type=HTML
        )
        found = homepage_icons(station.url("/old"), PAGE_CAP)
        assert found[0] == station.url("/new/i.png")

    def test_only_http_and_https_are_kept_at_most_a_few(self, station) -> None:
        icons = "".join(f'<link rel="icon" href="/{n}.png">' for n in range(MOST_TRIED))
        page = f'<link rel="icon" href="data:image/png;base64,AA">{icons}'
        station.routes["/"] = Route(body=page.encode(), content_type=HTML)
        found = homepage_icons(station.url("/"), PAGE_CAP)
        assert len(found) == MOST_TRIED
        assert all(address.startswith("http://") for address in found)

    def test_a_character_set_python_does_not_know_is_read_as_utf8(
        self, station
    ) -> None:
        station.routes["/"] = Route(
            body=b'<link rel="icon" href="/i.png">',
            content_type="text/html; charset=no-such-set",
        )
        assert homepage_icons(station.url("/"), PAGE_CAP)[0] == station.url("/i.png")

    def test_an_address_of_another_scheme_is_refused_unasked(self) -> None:
        with pytest.raises(StationStreamError):
            homepage_icons("ftp://x.example/", PAGE_CAP)
