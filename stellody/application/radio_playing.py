"""Playing a station: play and stop, nothing else (RADIO.md section 12).

There is no pause (Oliver's ruling): a station is live, so play always joins
it where the broadcast is now, which is what pressing play after a stop does.

**The station is connected before the device is opened**, since a station's
rate is known only once its first sound is decoded. Until it is ready within
`STARTUP_TIMEOUT_S` nothing else is touched; a station that is not ready is
closed and refused with the reason it gave.

Everything here runs off the interface thread: starting a station waits on
the network.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from stellody.application.radio_ports import (
    LivePlayback,
    LiveStation,
    StationOpener,
    StationUnavailableError,
)
from stellody.domain.playback import (
    STEREO_CHANNELS,
    OutputMode,
    OutputReport,
    OutputRequest,
    PlaybackError,
)
from stellody.domain.radio import Station, is_station_uuid
from stellody.domain.streaming import STARTUP_TIMEOUT_S, NowPlaying, StreamState

# A station states no depth: it is lossy.
NO_STATED_DEPTH = 0
NOT_READY = "{name} did not start: {reason}"
NO_REASON = "it did not answer in time"
TOO_MANY_CHANNELS = "{name} sends {channels} channels; only one or two can be played"
ENDED = "the stream ended"


@dataclass(frozen=True, slots=True)
class RadioStatus:
    """What the radio player can say about the station in hand."""

    station: Station | None
    state: StreamState
    now_playing: NowPlaying | None = None
    reason: str = ""


def _not_counted(_uuid: str) -> object:
    """Count nothing; for a player built without the directory."""
    return None


class RadioPlayer:
    """Starts and stops stations through the engine the library plays through."""

    def __init__(
        self,
        playback: LivePlayback,
        opener: StationOpener,
        count_play: Callable[[str], object] = _not_counted,
        startup_timeout_s: float = STARTUP_TIMEOUT_S,
    ) -> None:
        self._playback = playback
        self._opener = opener
        self._count_play = count_play
        self._startup_timeout_s = startup_timeout_s
        self._station: Station | None = None
        self._live: LiveStation | None = None

    @property
    def station(self) -> Station | None:
        """The station in hand, which a stop leaves selected."""
        return self._station

    def play(self, station: Station) -> OutputReport:
        """Connect to `station` and play it live; StationUnavailableError if not."""
        return self._start(station, counted=True)

    def reconnect(self) -> OutputReport | None:
        """Open the station playing again, where the output now is (FR-R73).

        The engine takes a new device only for the next stream it opens, so a
        station already playing moves by connecting again. It is the same
        listen, so the directory is not told of a second play. None when no
        station is connected.
        """
        if self._live is None or self._station is None:
            return None
        return self._start(self._station, counted=False)

    def _start(self, station: Station, counted: bool) -> OutputReport:
        """Connect and play; count the play with the directory where asked."""
        self.stop()
        self._station = station
        live = self._opener.open(station.stream_url)
        if not live.wait_until_ready(self._startup_timeout_s):
            reason = live.failure or NO_REASON
            live.close()
            raise StationUnavailableError(
                NOT_READY.format(name=station.name, reason=reason)
            )
        if live.channels > STEREO_CHANNELS:
            live.close()
            raise StationUnavailableError(
                TOO_MANY_CHANNELS.format(name=station.name, channels=live.channels)
            )
        request = OutputRequest(
            sample_rate=live.sample_rate,
            bit_depth=NO_STATED_DEPTH,
            mode=OutputMode.SHARED,
        )
        try:
            report = self._playback.load_live(live, request)
        except PlaybackError:
            live.close()
            raise
        self._live = live
        self._playback.play()
        if counted and is_station_uuid(station.uuid):
            self._count_play(station.uuid)
        return report

    def stop(self) -> None:
        """Disconnect; the station stays selected, its title is forgotten."""
        if self._live is None:
            return
        self._live = None
        self._playback.stop()

    def hold(self) -> None:
        """Fall silent while the output shows where it is going (FR-R84).

        Not a pause a listener can reach: `reconnect` or `let_go` ends it.
        """
        if self._live is not None and not self._playback.interrupted:
            self._playback.pause()

    def let_go(self) -> bool:
        """Disconnect, staying selected; True when a station was connected."""
        connected = self._live is not None
        self.stop()
        return connected

    def let_go_of_a_lost_device(self) -> bool:
        """Disconnect a station whose device went away; True when one was.

        It reads as stopped from here, so Play is offered for it at once: the
        station stays selected and plays again wherever the output now is
        (FR-R83). Nothing starts by itself, as a library track's pause stands.
        """
        return self._playback.interrupted and self.let_go()

    def status(self) -> RadioStatus:
        """Where the station in hand stands, with what it says is playing."""
        live = self._live
        if live is None:
            return RadioStatus(station=self._station, state=StreamState.STOPPED)
        failure = self._playback.failure
        if failure or self._playback.finished:
            return RadioStatus(
                station=self._station,
                state=StreamState.FAILED,
                reason=live.failure or failure or ENDED,
            )
        return RadioStatus(
            station=self._station,
            state=live.state,
            now_playing=live.now_playing,
            reason=live.failure,
        )
