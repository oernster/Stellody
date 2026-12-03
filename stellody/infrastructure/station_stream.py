"""Opening a station's stream (RADIO.md section 12).

The sixth module invariant 12 permits to open a connection; the only one that
hands an address to PyAV. A station is wherever its broadcaster serves it,
so it is held to a scheme rather than to hosts (Oliver's ruling): http or https
only, a redirect to anything else refused.

**Stellody owns the connection for an ordinary stream.** Measured in Phase 0:
FFmpeg reports a station's title once at opening, never again. So the request
is made here, asking for ICY metadata; `IcyFile` lifts each metadata block out
of the bytes as PyAV reads them, reporting every title. PyAV sees only the
audio. HLS is the exception: its segments are fetched by FFmpeg's
own demuxer, given the same user agent.

**A playlist is a pointer, not a stream.** A PLS or M3U answer is read and its
entries tried in order, at most `PLAYLIST_DEPTH` deep.

What goes out: the address, the user agent and `Icy-MetaData: 1`. A logo and
a homepage looked through for one are asked without the metadata request.
"""

from __future__ import annotations

import io
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator

import av
import numpy as np

from stellody.domain.radio import is_stream_address
from stellody.domain.station_icons import MOST_TRIED, icon_addresses
from stellody.domain.streaming import (
    PLAYLIST_CAP_BYTES,
    PLAYLIST_DEPTH,
    PlaylistKind,
    demuxer_for,
    entries_of,
    is_playlist,
    media_type,
    playable_entries,
    playlist_kind,
    stream_title_in,
)
from stellody.infrastructure.courtesy import USER_AGENT
from stellody.infrastructure.decode import DecodeError

# How long a silent station is waited on before the connection counts as lost.
READ_TIMEOUT_S = 10.0
# urllib sends this name as `Icy-metadata`; HTTP compares header names without
# case, so a server reads it the same.
ICY_REQUEST = "Icy-MetaData"
ICY_INTERVAL = "icy-metaint"
ICY_ASKED = "1"
# An ICY metadata block's length is one byte counting sixteen byte units.
ICY_UNIT_BYTES = 16
STREAM_SCHEMES = frozenset({"http", "https"})
FLOAT_FORMAT = "flt"
# What a logo's answer must say it is.
IMAGE_TYPES = "image/"
# What a homepage's answer must say it is; how it is read when it names
# no character set (or one Python does not know).
PAGE_TYPES = ("text/html", "application/xhtml")
PAGE_ENCODING = "utf-8"
# FFmpeg's option naming the user agent it sends for HLS.
FFMPEG_USER_AGENT = "user_agent"

TitleHeard = Callable[[str], None]


class StationStreamError(DecodeError):
    """A station's address could not be opened as sound."""


class StreamRedirects(urllib.request.HTTPRedirectHandler):
    """Follows a redirect only to another http or https address."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        """The onward request; a refusal for any other scheme."""
        if urllib.parse.urlsplit(newurl).scheme.lower() not in STREAM_SCHEMES:
            fp.close()
            raise urllib.error.URLError(f"redirect refused: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _opened(address: str, timeout_s: float, metadata: bool = True):
    """The answer to asking for `address`; StationStreamError when there is none.

    Metadata is asked for only when the answer is to be played.
    """
    if not is_stream_address(address):
        raise StationStreamError(f"not an http or https address: {address}")
    headers = {"User-Agent": USER_AGENT}
    if metadata:
        headers[ICY_REQUEST] = ICY_ASKED
    request = urllib.request.Request(address, headers=headers)
    opener = urllib.request.build_opener(StreamRedirects())
    try:
        return opener.open(request, timeout=timeout_s)
    except (OSError, ValueError, urllib.error.URLError) as error:
        raise StationStreamError(f"cannot reach {address}: {error}") from error


class IcyFile(io.RawIOBase):
    """The audio bytes of a stream, with its metadata blocks taken out.

    The server puts a metadata block after every `interval` bytes of audio; a
    block is one length byte, then that many sixteen byte units of text. Each
    title that differs from the last is reported.
    """

    def __init__(self, answer, interval: int, heard: TitleHeard) -> None:
        super().__init__()
        self._answer = answer
        self._interval = interval
        self._until_block = interval
        self._heard = heard
        self._last_title: str | None = None
        self._interrupted = False

    def readable(self) -> bool:
        """It is read from."""
        return True

    def interrupt(self) -> None:
        """Answer the next read as the end of the stream; frees nothing."""
        self._interrupted = True

    def readinto(self, buffer) -> int:
        """Audio bytes into `buffer`; nought at the end of the stream."""
        if self._interrupted:
            return 0
        at_block = self._interval and self._until_block == 0
        if at_block and not self._read_block():
            return 0
        wanted = len(buffer)
        if self._interval:
            wanted = min(wanted, self._until_block)
        data = self._answer.read(wanted)
        if not data:
            return 0
        buffer[: len(data)] = data
        if self._interval:
            self._until_block -= len(data)
        return len(data)

    def close(self) -> None:
        """Let go of the connection too."""
        self._answer.close()
        super().close()

    def _read_block(self) -> bool:
        """Read one metadata block and report its title; False at the end."""
        length = self._exactly(1)
        if not length:
            return False
        block = self._exactly(length[0] * ICY_UNIT_BYTES)
        title = stream_title_in(block) if block else None
        if title is not None and title != self._last_title:
            self._last_title = title
            self._heard(title)
        self._until_block = self._interval
        return True

    def _exactly(self, count: int) -> bytes:
        """`count` bytes, fewer only at the end of the stream."""
        gathered = b""
        while len(gathered) < count:
            piece = self._answer.read(count - len(gathered))
            if not piece:
                break
            gathered += piece
        return gathered


class AvPcmStream:
    """A decoded connection: its shape known once the first frame is in.

    Closed only by the thread iterating it; another thread asks it to end with
    `interrupt`, since freeing the decoder under a running decode ended the
    process (measured: exit code 3).
    """

    def __init__(
        self,
        container,
        closing: Callable[[], None],
        interrupting: Callable[[], None] | None = None,
    ) -> None:
        self._container = container
        self._closing = closing
        self._interrupting = interrupting or _nothing
        self._interrupted = False
        try:
            self._stream = container.streams.audio[0]
            self._frames = container.decode(self._stream)
            self._first = next(self._frames)
        except (IndexError, StopIteration, av.FFmpegError, OSError) as error:
            self.close()
            raise StationStreamError(f"no sound in the stream: {error}") from error
        self._sample_rate = int(self._first.sample_rate)
        self._channels = int(self._first.layout.nb_channels)
        self._resampler = av.AudioResampler(
            format=FLOAT_FORMAT, layout=self._first.layout, rate=self._sample_rate
        )

    @property
    def sample_rate(self) -> int:
        """Frames a second."""
        return self._sample_rate

    @property
    def channels(self) -> int:
        """Channels per frame."""
        return self._channels

    def __iter__(self) -> Iterator[np.ndarray]:
        """Float blocks shaped (frames, channels) until the stream ends."""
        yield from self._resampled(self._first)
        for frame in self._frames:
            if self._interrupted:
                return
            yield from self._resampled(frame)

    def interrupt(self) -> None:
        """Ask the blocks to end at the next frame; frees nothing."""
        self._interrupted = True
        self._interrupting()

    def close(self) -> None:
        """Let go of the decoder and the connection; safe more than once."""
        try:
            self._container.close()
        finally:
            self._closing()

    def _resampled(self, frame) -> Iterator[np.ndarray]:
        """One decoded frame as packed floats."""
        for block in self._resampler.resample(frame):
            yield block.to_ndarray().reshape(-1, self._channels)


def connect(
    address: str,
    heard: TitleHeard,
    timeout_s: float = READ_TIMEOUT_S,
    depth: int = 0,
) -> AvPcmStream:
    """A station's sound, following playlists; StationStreamError when none."""
    answer = _opened(address, timeout_s)
    kind = answer.headers.get("Content-Type", "")
    where = answer.geturl()
    if not is_playlist(kind, urllib.parse.urlsplit(where).path):
        return _decoded_direct(answer, kind, heard)
    text = _playlist_text(answer)
    if playlist_kind(text) is PlaylistKind.HLS:
        return _decoded_hls(where, timeout_s)
    if depth >= PLAYLIST_DEPTH:
        raise StationStreamError(f"playlists nested too deep at {where}")
    entries = playable_entries(
        tuple(urllib.parse.urljoin(where, entry) for entry in entries_of(text))
    )
    failures = []
    for entry in entries:
        try:
            return connect(entry, heard, timeout_s, depth + 1)
        except StationStreamError as error:
            failures.append(str(error))
    raise StationStreamError(f"no entry of {where} played: {failures}")


def _playlist_text(answer) -> str:
    """A playlist's text, refused past `PLAYLIST_CAP_BYTES`."""
    try:
        body = answer.read(PLAYLIST_CAP_BYTES + 1)
    except OSError as error:
        raise StationStreamError(f"cannot read the playlist: {error}") from error
    finally:
        answer.close()
    if len(body) > PLAYLIST_CAP_BYTES:
        raise StationStreamError("the playlist is larger than any real one")
    return body.decode("utf-8", errors="replace")


def _decoded_direct(answer, kind: str, heard: TitleHeard) -> AvPcmStream:
    """An ordinary stream, read through `IcyFile` so every title is seen."""
    interval = _interval(answer.headers.get(ICY_INTERVAL, ""))
    reading = IcyFile(answer, interval, heard)
    try:
        container = av.open(reading, format=demuxer_for(kind))
    except (av.FFmpegError, OSError, ValueError) as error:
        reading.close()
        raise StationStreamError(f"cannot decode the stream: {error}") from error
    return AvPcmStream(container, reading.close, reading.interrupt)


def _decoded_hls(address: str, timeout_s: float) -> AvPcmStream:
    """An HLS stream, fetched segment by segment by FFmpeg itself."""
    try:
        container = av.open(
            address, options={FFMPEG_USER_AGENT: USER_AGENT}, timeout=timeout_s
        )
    except (av.FFmpegError, OSError, ValueError) as error:
        raise StationStreamError(f"cannot open the HLS stream: {error}") from error
    return AvPcmStream(container, _nothing)


def fetch_logo(
    address: str, cap_bytes: int, timeout_s: float = READ_TIMEOUT_S
) -> bytes:
    """A station's logo, as the bytes its address answers (RADIO.md FR-R36).

    The same module and rule as the stream (Oliver's ruling): http or https
    only. Refused unless the answer says it is an image and stays within
    `cap_bytes`, which is read before anything else is believed.
    """
    answer = _opened(address, timeout_s, metadata=False)
    try:
        kind = media_type(answer.headers.get("Content-Type", ""))
        if not kind.startswith(IMAGE_TYPES):
            raise StationStreamError(f"not a picture: {kind or 'unstated'}")
        body = answer.read(cap_bytes + 1)
    except OSError as error:
        raise StationStreamError(f"cannot read the logo: {error}") from error
    finally:
        answer.close()
    if len(body) > cap_bytes:
        raise StationStreamError("the logo is larger than allowed")
    return body


def homepage_icons(
    address: str, cap_bytes: int, timeout_s: float = READ_TIMEOUT_S
) -> tuple[str, ...]:
    """The pictures a station's homepage offers as its logo (RADIO.md FR-R81).

    Asked only when the directory's favicon gives nothing to show. The page is
    read no further than `cap_bytes`, which holds its head; the addresses are
    resolved against wherever the page was finally found and only http or
    https ones kept, at most `MOST_TRIED`, most fitting first.
    """
    answer = _opened(address, timeout_s, metadata=False)
    try:
        kind = media_type(answer.headers.get("Content-Type", ""))
        if not kind.startswith(PAGE_TYPES):
            raise StationStreamError(f"not a page: {kind or 'unstated'}")
        body = answer.read(cap_bytes)
        found_at = answer.geturl()
        charset = answer.headers.get_content_charset() or PAGE_ENCODING
    except OSError as error:
        raise StationStreamError(f"cannot read the homepage: {error}") from error
    finally:
        answer.close()
    try:
        page = body.decode(charset, errors="replace")
    except LookupError:
        page = body.decode(PAGE_ENCODING, errors="replace")
    resolved = (urllib.parse.urljoin(found_at, href) for href in icon_addresses(page))
    kept = [found for found in dict.fromkeys(resolved) if is_stream_address(found)]
    return tuple(kept[:MOST_TRIED])


def _interval(header: str) -> int:
    """The metadata interval a server states; nought where it states none."""
    try:
        interval = int(header.strip())
    except ValueError:
        return 0
    return max(0, interval)


def _nothing() -> None:
    """Nothing further to let go of."""
