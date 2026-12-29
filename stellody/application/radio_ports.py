"""What radio needs from outside, stated as ports (RADIO.md 11 and 12).

The directory decides which mirror to ask, what to ask and what to keep; how a
question crosses the network is infrastructure's. Two ports, because the two
ways out are different machinery: an HTTP request answered with JSON; a DNS
service record naming the mirrors.

Playing a station takes three more: something that opens a station, the
opened station itself and the engine that feeds it. The opened station is
handed from one infrastructure piece to the other through here without the
application looking inside it, since its sound is numpy arrays and this layer
holds no framework.
"""

from __future__ import annotations

import pathlib
from typing import Protocol

from stellody.domain.playback import OutputReport, OutputRequest, PlaybackError
from stellody.domain.radio import Parameters, Station
from stellody.domain.radio_library import Favourite, Played, StationHealth
from stellody.domain.streaming import NowPlaying, StreamState


class RadioDirectoryError(Exception):
    """Something the radio directory could not do."""


class DirectoryRequestError(RadioDirectoryError):
    """One request to one host failed: unreached, refused, timed out or garbled.

    Raised by a transport for that one host only; the directory answers it by
    asking the next mirror.
    """


class DirectoryUnreachableError(RadioDirectoryError):
    """No mirror of the directory answered."""


class MalformedStationError(RadioDirectoryError, ValueError):
    """A station identity that is not one, refused before anything is asked."""


class DirectoryTransport(Protocol):
    """Asks one host one question over HTTPS and hands back the decoded JSON."""

    def get_json(self, host: str, path: str, parameters: Parameters = ()) -> object:
        """The JSON `host` answers at `path`; raises DirectoryRequestError."""


class MirrorRecords(Protocol):
    """Reads a DNS service record."""

    def targets(self, service: str) -> tuple[str, ...]:
        """The hosts the record names; empty when it cannot be read."""


class RadioStore(Protocol):
    """What Radio mode keeps, in the library database (RADIO.md 13)."""

    def save_station(self, station: Station, seen_at: float) -> None:
        """Keep everything needed to play `station`."""

    def station(self, uuid: str) -> Station | None:
        """The station kept under `uuid`."""

    def station_by_address(self, url: str) -> Station | None:
        """A kept station with this address."""

    def favourites(self) -> tuple[Favourite, ...]:
        """Every favourite in the listener's order."""

    def put_favourite(self, favourite: Favourite) -> None:
        """Keep a favourite as given."""

    def remove_favourite(self, uuid: str) -> None:
        """Forget a favourite."""

    def record_play(self, played: Played) -> None:
        """Keep one play."""

    def finish_play(self, played: Played) -> None:
        """Keep how long the play begun at `played.played_at` lasted."""

    def plays(self) -> tuple[Played, ...]:
        """Every play kept."""

    def add_custom(self, name: str, url: str, added_at: float) -> Station:
        """Keep a station of the listener's own."""

    def customs(self) -> tuple[Station, ...]:
        """The listener's own stations."""

    def remove_custom(self, uuid: str, number: int) -> None:
        """Forget one of the listener's own stations everywhere."""

    def health(self, uuid: str) -> StationHealth:
        """How the station's recent plays went."""

    def set_health(self, uuid: str, health: StationHealth) -> None:
        """Keep how the station's recent plays went."""


class StationLogos(Protocol):
    """Each station's logo as a file on disk (RADIO.md FR-R36)."""

    def logo(self, station: Station) -> pathlib.Path | None:
        """The station's logo file; None where there is none to show."""


class StationUnavailableError(PlaybackError):
    """A station that could not be started, with the reason."""


class LiveStation(Protocol):
    """A station being connected to, buffered and kept connected."""

    @property
    def sample_rate(self) -> int:
        """Its rate; nought until it has connected."""

    @property
    def channels(self) -> int:
        """Its channels; nought until it has connected."""

    @property
    def state(self) -> StreamState:
        """Where its connection stands."""

    @property
    def now_playing(self) -> NowPlaying | None:
        """What it last said is playing; None until it says."""

    @property
    def failure(self) -> str:
        """Why its last connection ended; empty while none has."""

    def wait_until_ready(self, timeout_s: float) -> bool:
        """Whether it went live within `timeout_s`."""

    def close(self) -> None:
        """Stop connecting and let go."""


class StationOpener(Protocol):
    """Begins connecting to a station's address."""

    def open(self, address: str) -> LiveStation:
        """The station, connecting on a thread of its own."""


class LivePlayback(Protocol):
    """The engine as radio uses it: a live load, play, a hold and stop."""

    @property
    def finished(self) -> bool:
        """Whether the open source has ended."""

    @property
    def failure(self) -> str:
        """Why the open stream stopped by itself; empty while it has not."""

    @property
    def interrupted(self) -> bool:
        """Whether the open stream stopped because its device went away."""

    def load_live(self, station: LiveStation, request: OutputRequest) -> OutputReport:
        """Open the device for `station` and feed it; the stream as opened."""

    def play(self) -> None:
        """Start feeding."""

    def pause(self) -> None:
        """Fall silent, keeping the device; only while an output settles."""

    def stop(self) -> None:
        """End feeding, release the device and close the source."""
