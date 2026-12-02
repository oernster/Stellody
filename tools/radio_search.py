"""Ask the live Radio Browser directory by hand (RADIO.md section 11).

A developer's check that the directory client works against the real service.
The suite never runs it: every test stands in front of a port or a loopback
server. It goes through the same `RadioDirectory` and transport the
application will, so what it prints is what Stellody would be told.

    venv\\Scripts\\python.exe tools\\radio_search.py jazz --country GB
    venv\\Scripts\\python.exe tools\\radio_search.py --check-fallbacks
"""

from __future__ import annotations

import argparse
import sys
import time

from PySide6.QtCore import QCoreApplication

from stellody.application.radio_directory import RadioDirectory
from stellody.application.radio_ports import (
    DirectoryRequestError,
    DirectoryUnreachableError,
)
from stellody.domain.radio import (
    ALL_MIRRORS_HOST,
    FALLBACK_MIRRORS,
    MIRROR_SERVICE,
    SERVERS_PATH,
    FacetKind,
    StationQuery,
    facet_path,
    mirrors_from_servers,
)
from stellody.infrastructure.radio_browser import (
    QtMirrorRecords,
    RadioBrowserTransport,
    shuffled,
)

SHOWN_BY_DEFAULT = 10


def _arguments() -> argparse.Namespace:
    """What to search for and how much to show."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("name", nargs="?", default="", help="part of a name")
    parser.add_argument("--country", default="", help="a two letter code")
    parser.add_argument("--tag", action="append", default=[], help="a genre tag")
    parser.add_argument("--show", type=int, default=SHOWN_BY_DEFAULT)
    parser.add_argument(
        "--check-fallbacks",
        action="store_true",
        help="ask each built-in mirror whether it answers",
    )
    return parser.parse_args()


def _check_fallbacks(transport: RadioBrowserTransport) -> int:
    """Ask every built-in mirror one small question; how many did not answer."""
    silent = 0
    for host in FALLBACK_MIRRORS:
        try:
            transport.get_json(host, facet_path(FacetKind.CODECS))
            print(f"  {host}: answers")
        except DirectoryRequestError as error:
            silent += 1
            print(f"  {host}: no answer ({error})")
    return silent


def main() -> int:
    """Print the mirrors, then one page of stations; non-zero on failure."""
    arguments = _arguments()
    application = QCoreApplication(sys.argv[:1])
    transport = RadioBrowserTransport()
    records = QtMirrorRecords()
    print(f"service record {MIRROR_SERVICE}: {records.targets(MIRROR_SERVICE)}")
    try:
        listed = transport.get_json(ALL_MIRRORS_HOST, SERVERS_PATH)
        print(f"server list: {mirrors_from_servers(listed)}")
    except DirectoryRequestError as error:
        print(f"server list: unreadable ({error})")
    if arguments.check_fallbacks:
        print("built-in mirrors:")
        return 1 if _check_fallbacks(transport) else 0
    directory = RadioDirectory(transport, records, time.monotonic, shuffled)
    print(f"asking in this order: {directory.mirrors()}")
    query = StationQuery(
        name=arguments.name, countrycode=arguments.country, tags=tuple(arguments.tag)
    )
    try:
        stations = directory.search(query)
    except DirectoryUnreachableError as error:
        print(f"search failed: {error}")
        return 1
    print(f"{len(stations)} stations on the first page; the first {arguments.show}:")
    for station in stations[: arguments.show]:
        tags = ", ".join(station.tags[:2])
        print(
            f"  {station.name} | {station.countrycode} | {tags} | "
            f"{station.codec} {station.bitrate}k | {station.stream_url}"
        )
    del application
    return 0


if __name__ == "__main__":
    sys.exit(main())
