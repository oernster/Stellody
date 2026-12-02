"""The pure rules of playing a station (RADIO.md section 12)."""

from __future__ import annotations

import pytest

from stellody.domain.streaming import (
    RECONNECT_DELAYS_S,
    RECONNECT_GIVE_UP_S,
    RECONNECT_STEADY_S,
    NowPlaying,
    PlaylistKind,
    demuxer_for,
    entries_of,
    frames_in,
    is_playlist,
    m3u_entries,
    media_type,
    now_playing_from,
    playable_entries,
    playlist_kind,
    pls_entries,
    reconnect_delay,
    stream_title_in,
)

PLS = """[playlist]
NumberOfEntries=2
File2=http://two.example/stream
Title1=One
File1= https://one.example/stream
Length1=-1
"""
M3U = """#EXTM3U
#EXTINF:-1,One
http://one.example/stream

relative/stream.mp3
"""
HLS = "#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:6\nsegment0.ts\n"


class TestPlaylists:
    """FR-R17 and FR-R18."""

    @pytest.mark.parametrize(
        ("content_type", "path"),
        [
            ("audio/x-scpls", "/listen"),
            ("Audio/X-MpegURL; charset=utf-8", "/listen"),
            ("application/vnd.apple.mpegurl", "/live"),
            ("text/plain", "/station.PLS"),
            ("application/octet-stream", "/station.m3u8"),
        ],
    )
    def test_a_playlist_is_known_by_its_type_or_its_name(
        self, content_type: str, path: str
    ) -> None:
        assert is_playlist(content_type, path)

    def test_a_stream_is_not_a_playlist(self) -> None:
        assert not is_playlist("audio/mpeg", "/stream.mp3")

    def test_a_playlist_with_media_tags_is_hls(self) -> None:
        assert playlist_kind(HLS) is PlaylistKind.HLS

    def test_a_pls_is_known_by_its_header(self) -> None:
        assert playlist_kind("\n  [Playlist]\nFile1=x") is PlaylistKind.PLS

    def test_anything_else_is_read_as_m3u(self) -> None:
        assert playlist_kind(M3U) is PlaylistKind.M3U

    def test_pls_entries_come_in_their_numbered_order(self) -> None:
        assert pls_entries(PLS) == (
            "https://one.example/stream",
            "http://two.example/stream",
        )

    def test_m3u_entries_skip_comments_and_blanks(self) -> None:
        assert m3u_entries(M3U) == (
            "http://one.example/stream",
            "relative/stream.mp3",
        )

    def test_either_wrapper_is_read_by_its_own_kind(self) -> None:
        assert entries_of(PLS) == pls_entries(PLS)
        assert entries_of(M3U) == m3u_entries(M3U)

    def test_only_http_and_https_entries_are_played(self) -> None:
        entries = ("rtsp://x/y", "https://a/b", "file:///c", "HTTP://d/e")
        assert playable_entries(entries) == ("https://a/b", "HTTP://d/e")


class TestDemuxers:
    def test_a_known_type_names_its_demuxer(self) -> None:
        assert demuxer_for("audio/aacp") == "aac"
        assert demuxer_for("audio/mpeg; charset=x") == "mp3"

    def test_an_unknown_type_lets_ffmpeg_probe(self) -> None:
        assert demuxer_for("application/octet-stream") is None

    def test_the_media_type_is_bare_and_lower(self) -> None:
        assert media_type(" Audio/OGG ; codecs=opus") == "audio/ogg"


class TestTitles:
    """FR-R23."""

    def test_a_block_names_its_title(self) -> None:
        block = b"StreamTitle='Miles Davis - So What';StreamUrl='';\0\0\0"
        assert stream_title_in(block) == "Miles Davis - So What"

    def test_a_block_with_no_title_names_none(self) -> None:
        assert stream_title_in(b"StreamUrl='x';\0") is None

    def test_latin_1_is_read_when_utf_8_will_not(self) -> None:
        assert stream_title_in("StreamTitle='Björk';".encode("latin-1")) == "Björk"

    def test_utf_8_is_read_as_utf_8(self) -> None:
        assert stream_title_in("StreamTitle='Sigur Rós';".encode()) == "Sigur Rós"

    def test_a_title_is_tidied_and_split_at_the_first_separator(self) -> None:
        assert now_playing_from("  Nina   Simone -  Feeling Good - Live ") == (
            NowPlaying(
                text="Nina Simone - Feeling Good - Live",
                artist="Nina Simone",
                title="Feeling Good - Live",
            )
        )

    @pytest.mark.parametrize("raw", ["Station ident", " - Only a title", "Artist - "])
    def test_a_title_that_will_not_split_is_kept_whole(self, raw: str) -> None:
        found = now_playing_from(raw)
        assert found is not None
        assert found.artist == ""
        assert found.title == found.text == " ".join(raw.split())

    def test_an_empty_title_says_nothing(self) -> None:
        assert now_playing_from("   ") is None


class TestReconnecting:
    """FR-R20 and FR-R21: the schedule, against time since the drop."""

    def test_the_opening_delays_come_in_turn(self) -> None:
        elapsed = 0.0
        taken = []
        for attempt in range(len(RECONNECT_DELAYS_S)):
            delay = reconnect_delay(attempt, elapsed)
            assert delay is not None
            taken.append(delay)
            elapsed += delay
        assert tuple(taken) == RECONNECT_DELAYS_S

    def test_later_attempts_wait_the_steady_delay(self) -> None:
        assert reconnect_delay(len(RECONNECT_DELAYS_S), 0.0) == RECONNECT_STEADY_S

    def test_no_attempt_begins_past_the_limit(self) -> None:
        late = RECONNECT_GIVE_UP_S - RECONNECT_STEADY_S + 1
        assert reconnect_delay(len(RECONNECT_DELAYS_S) + 3, late) is None

    def test_an_attempt_ending_on_the_limit_is_still_made(self) -> None:
        on_time = RECONNECT_GIVE_UP_S - RECONNECT_STEADY_S
        assert reconnect_delay(len(RECONNECT_DELAYS_S), on_time) == (RECONNECT_STEADY_S)

    def test_a_stretch_is_counted_in_frames(self) -> None:
        assert frames_in(0.5, 48000) == 24000
