"""Station logos, fetched once and kept on disk (RADIO.md FR-R36, FR-R81).

A station's favicon is fetched through the function handed in
(`station_stream.fetch_logo` in the application, which holds the network
machinery), checked to be a picture worth showing, scaled down and kept under
Stellody's own data directory. Where the favicon gives nothing to show, the
station's homepage is asked which pictures it offers (`find`), icons before
the picture it offers when shared; the first worth showing is kept. What
came of it is recorded in the radio tables, so a station with nothing to show
is not asked about again.

A station refused before homepages were looked through (`REFUSED`, written by
earlier releases) has its homepage asked once; its favicon was already tried.

Asked off the interface thread: a fetch waits on the network. Nothing here
blocks playback, which never asks for a logo.
"""

from __future__ import annotations

import hashlib
import os
import pathlib
from collections.abc import Callable, Iterator
from typing import Protocol

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from stellody.domain.radio import Station, is_stream_address
from stellody.infrastructure.decode import DecodeError

# The most of a logo that is read; real favicons are a few kilobytes.
KIBIBYTE = 1024
LOGO_CAP_KIBIBYTES = 512
LOGO_CAP_BYTES = LOGO_CAP_KIBIBYTES * KIBIBYTE
# A logo smaller than this on either side is drawn as a fallback tile instead.
MIN_LOGO_PX = 32
# The largest edge kept; the interface scales down from it, never up.
LOGO_EDGE_PX = 256
# The most of a homepage that is read; its icons are named in its head.
HOMEPAGE_CAP_KIBIBYTES = 512
HOMEPAGE_CAP_BYTES = HOMEPAGE_CAP_KIBIBYTES * KIBIBYTE
HELD = "held"
# The favicon alone was refused: what earlier releases recorded.
REFUSED = "refused"
# The favicon and the homepage's pictures were all tried; none is worth showing.
UNFOUND = "unfound"
SAVED_FORMAT = "PNG"
SAVED_SUFFIX = ".png"
PENDING_SUFFIX = ".writing"
# How much of a name's digest a file is named by.
NAME_DIGITS = 32

Fetch = Callable[[str], bytes]
# A homepage's address to the pictures it offers, most fitting first.
Find = Callable[[str], tuple[str, ...]]


class LogoRecords(Protocol):
    """Where what came of each fetch is written down."""

    def logo(self, uuid: str) -> tuple[str, str] | None:
        """(local path, status) for a station; None if never fetched."""

    def set_logo(
        self, uuid: str, source_url: str, local_path: str, at: float, status: str
    ) -> None:
        """Record what fetching a station's logo came to."""


class LogoCache:
    """Each station's logo as a file on disk; None to draw a fallback."""

    def __init__(
        self,
        fetch: Fetch,
        find: Find,
        records: LogoRecords,
        directory: pathlib.Path,
        clock: Callable[[], float],
    ) -> None:
        self._fetch = fetch
        self._find = find
        self._records = records
        self._directory = directory
        self._clock = clock

    def logo(self, station: Station) -> pathlib.Path | None:
        """The station's logo file; None where there is none to show."""
        known = self._records.logo(station.uuid)
        favicon_tried = False
        if known is not None:
            path, status = known
            if status == UNFOUND:
                return None
            if status == HELD and pathlib.Path(path).is_file():
                return pathlib.Path(path)
            favicon_tried = status == REFUSED
        for source in self._sources(station, favicon_tried):
            kept = self._kept(station, source)
            if kept is not None:
                self._records.set_logo(
                    station.uuid, source, str(kept), self._clock(), HELD
                )
                return kept
        self._records.set_logo(station.uuid, "", "", self._clock(), UNFOUND)
        return None

    def _sources(self, station: Station, favicon_tried: bool) -> Iterator[str]:
        """Where a logo may be had: the favicon, then the homepage's pictures.

        The homepage is asked only once the favicon has given nothing.
        """
        if station.favicon and not favicon_tried:
            yield station.favicon
        if not is_stream_address(station.homepage):
            return
        try:
            yield from self._find(station.homepage)
        except DecodeError:
            return

    def _kept(self, station: Station, source: str) -> pathlib.Path | None:
        """Fetch, check, scale and save one logo; None if it is not worth it."""
        try:
            data = self._fetch(source)
        except DecodeError:
            return None
        image = QImage()
        if not image.loadFromData(data):
            return None
        if min(image.width(), image.height()) < MIN_LOGO_PX:
            return None
        if max(image.width(), image.height()) > LOGO_EDGE_PX:
            image = image.scaled(
                LOGO_EDGE_PX,
                LOGO_EDGE_PX,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        digest = hashlib.sha256(station.uuid.encode("utf-8")).hexdigest()
        target = self._directory / f"{digest[:NAME_DIGITS]}{SAVED_SUFFIX}"
        pending = target.with_suffix(SAVED_SUFFIX + PENDING_SUFFIX)
        if not image.save(str(pending), SAVED_FORMAT):
            return None
        os.replace(pending, target)
        return target
