"""The rules of playing a station's stream, pure (RADIO.md section 12).

What a playlist wrapper holds, what a stream's metadata says, how long to wait
before connecting again and what state a station is in. Everything here reads
text or bytes somebody else sent, so nothing is believed until checked.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum

from stellody.domain.radio import SECONDS_PER_MINUTE, is_stream_address

# How long a station may take to start before it is given up on.
STARTUP_TIMEOUT_S = 15.0
# How much decoded sound is held before playing begins, so the first second
# is not silence padding while the stream catches up.
PREBUFFER_S = 1.0
# The most decoded sound held ahead of the device. A live stream arrives at
# its own pace, so this bounds only a server's burst on connecting.
BUFFER_CEILING_S = 8.0
# The waits before each reconnection, then the wait between later ones, then
# how long after a drop the attempts stop.
RECONNECT_DELAYS_S = (1.0, 2.0, 4.0, 8.0, 16.0)
RECONNECT_STEADY_S = 30.0
RECONNECT_GIVE_UP_MINUTES = 5
RECONNECT_GIVE_UP_S = float(RECONNECT_GIVE_UP_MINUTES * SECONDS_PER_MINUTE)

# How deep one playlist may point into another before it is refused.
PLAYLIST_DEPTH = 2
# The most of a playlist that is read; real ones are a few hundred bytes.
KIBIBYTE = 1024
PLAYLIST_CAP_KIBIBYTES = 64
PLAYLIST_CAP_BYTES = PLAYLIST_CAP_KIBIBYTES * KIBIBYTE

# What marks a playlist as HLS rather than a wrapper round a stream.
HLS_MARK = "#EXT-X-"
PLS_HEADER = "[playlist]"
_PLS_ENTRY = re.compile(r"^\s*file(\d+)\s*=\s*(\S.*?)\s*$", re.IGNORECASE)
PLAYLIST_TYPES = frozenset(
    {
        "audio/x-scpls",
        "audio/scpls",
        "audio/x-mpegurl",
        "audio/mpegurl",
        "application/x-mpegurl",
        "application/vnd.apple.mpegurl",
        "application/pls+xml",
    }
)
PLAYLIST_SUFFIXES = (".pls", ".m3u", ".m3u8")

# The demuxer FFmpeg is told to use for each stream type, where the type says.
DEMUXERS: Mapping[str, str] = {
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/aac": "aac",
    "audio/aacp": "aac",
    "audio/x-aac": "aac",
    "audio/ogg": "ogg",
    "application/ogg": "ogg",
    "audio/opus": "ogg",
    "audio/flac": "flac",
    "audio/x-flac": "flac",
}

# What a stream's metadata block names its title with; how an artist is set
# apart from a title inside it.
ICY_TITLE = re.compile(r"StreamTitle='(.*?)';", re.DOTALL)
TITLE_SEPARATOR = " - "
# ICY metadata is meant to be text in the stream's own encoding, which nothing
# states; UTF-8 is what most servers send and Latin-1 cannot fail.
ICY_ENCODINGS = ("utf-8", "latin-1")


class StreamState(Enum):
    """Where a station's connection stands."""

    CONNECTING = "connecting"
    LIVE = "live"
    RECONNECTING = "reconnecting"
    FAILED = "failed"
    STOPPED = "stopped"


class PlaylistKind(Enum):
    """What a playlist answer is."""

    PLS = "pls"
    M3U = "m3u"
    HLS = "hls"


def media_type(content_type: str) -> str:
    """The bare media type, parameters dropped, lower case."""
    return content_type.split(";", 1)[0].strip().lower()


def is_playlist(content_type: str, path: str) -> bool:
    """Whether an answer should be read as a playlist rather than played."""
    return media_type(content_type) in PLAYLIST_TYPES or path.lower().endswith(
        PLAYLIST_SUFFIXES
    )


def playlist_kind(text: str) -> PlaylistKind:
    """Which of the three a playlist's text is."""
    if HLS_MARK in text:
        return PlaylistKind.HLS
    if text.lstrip().lower().startswith(PLS_HEADER):
        return PlaylistKind.PLS
    return PlaylistKind.M3U


def pls_entries(text: str) -> tuple[str, ...]:
    """A PLS playlist's addresses in their numbered order."""
    numbered: list[tuple[int, str]] = []
    for line in text.splitlines():
        found = _PLS_ENTRY.match(line)
        if found is not None:
            numbered.append((int(found.group(1)), found.group(2)))
    return tuple(address for _number, address in sorted(numbered))


def m3u_entries(text: str) -> tuple[str, ...]:
    """An M3U playlist's entries in order, comments and blanks left out.

    Relative entries are kept; the opener resolves them against the playlist's
    own address, which only it holds.
    """
    lines = (line.strip() for line in text.splitlines())
    return tuple(line for line in lines if line and not line.startswith("#"))


def entries_of(text: str) -> tuple[str, ...]:
    """A wrapper playlist's entries, whichever kind it is."""
    if playlist_kind(text) is PlaylistKind.PLS:
        return pls_entries(text)
    return m3u_entries(text)


def demuxer_for(content_type: str) -> str | None:
    """The demuxer a stream type names; None to let FFmpeg probe."""
    return DEMUXERS.get(media_type(content_type))


def playable_entries(entries: tuple[str, ...]) -> tuple[str, ...]:
    """The entries that are http or https addresses, in order."""
    return tuple(entry for entry in entries if is_stream_address(entry))


@dataclass(frozen=True, slots=True)
class NowPlaying:
    """What a stream says is playing, as said and split where it can be."""

    text: str
    artist: str = ""
    title: str = ""


def now_playing_from(raw: str) -> NowPlaying | None:
    """A stream title tidied and split; None when it says nothing."""
    text = " ".join(raw.split())
    if not text:
        return None
    artist, separator, title = text.partition(TITLE_SEPARATOR)
    if not separator or not artist.strip() or not title.strip():
        return NowPlaying(text=text, title=text)
    return NowPlaying(text=text, artist=artist.strip(), title=title.strip())


def stream_title_in(block: bytes) -> str | None:
    """The StreamTitle an ICY metadata block carries; None when it has none."""
    raw = block.rstrip(b"\0")
    for encoding in ICY_ENCODINGS:
        try:
            text = raw.decode(encoding)
        except UnicodeDecodeError:
            continue
        found = ICY_TITLE.search(text)
        return None if found is None else found.group(1)
    return None  # pragma: no cover - Latin-1 decodes every byte


def reconnect_delay(attempt: int, since_drop_s: float) -> float | None:
    """How long to wait before attempt `attempt`; None once it is time to stop.

    Attempts count from nought. The schedule's opening delays are used in
    turn, then the steady one; no attempt is begun past the give-up time.
    """
    delay = (
        RECONNECT_DELAYS_S[attempt]
        if attempt < len(RECONNECT_DELAYS_S)
        else RECONNECT_STEADY_S
    )
    if since_drop_s + delay > RECONNECT_GIVE_UP_S:
        return None
    return delay


def frames_in(seconds: float, sample_rate: int) -> int:
    """How many frames that long a stretch holds at this rate."""
    return round(seconds * sample_rate)
