"""What the radio directory needs from outside, stated as ports (RADIO.md 11).

The directory decides which mirror to ask, what to ask and what to keep; how a
question crosses the network is infrastructure's. Two ports, because the two
ways out are different machinery: an HTTP request answered with JSON; a DNS
service record naming the mirrors.
"""

from __future__ import annotations

from typing import Protocol

from stellody.domain.radio import Parameters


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
