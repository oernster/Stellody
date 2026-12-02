"""Play a live station through Stellody's own engine, by hand (RADIO.md 12).

The check a listener's ears make: the station is found in the directory (or
given as an address), connected, then fed through the same equalizer, volume,
meter and device a track goes through. Every second it prints the connection
state, what the station says is playing and the meter's loudest band, so the
visualiser's tap is seen working on a real device. Never run by the suite.

    venv\\Scripts\\python.exe tools\\radio_play.py "Jazz London" --seconds 20
    venv\\Scripts\\python.exe tools\\radio_play.py --url https://example/live --eq-test
"""

from __future__ import annotations

import argparse
import sys
import time

from PySide6.QtCore import QCoreApplication

from stellody.application.radio_directory import RadioDirectory
from stellody.application.radio_playing import RadioPlayer
from stellody.application.radio_ports import DirectoryUnreachableError
from stellody.domain.equalising import (
    BAND_FREQUENCIES,
    MINIMUM_GAIN_DB,
    Equalisation,
)
from stellody.domain.playback import PlaybackError
from stellody.domain.radio import Station, StationQuery
from stellody.infrastructure.audio import WasapiPlayback
from stellody.infrastructure.live_reader import LiveStations
from stellody.infrastructure.radio_browser import (
    QtMirrorRecords,
    RadioBrowserTransport,
    shuffled,
)
from stellody.infrastructure.station_stream import connect

SECONDS_BY_DEFAULT = 15
# Gentler than the file's own level, since this plays out of the speakers.
VOLUME_BY_DEFAULT = 0.5
QUIETER = 0.5
REPORT_EVERY_S = 1.0
# The band cut halfway through an equalizer test: the middle of the range.
CUT_BAND = BAND_FREQUENCIES.index(1000)


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("name", nargs="?", default="", help="part of a name")
    parser.add_argument("--url", default="", help="a stream address instead")
    parser.add_argument("--seconds", type=int, default=SECONDS_BY_DEFAULT)
    parser.add_argument("--volume", type=float, default=VOLUME_BY_DEFAULT)
    parser.add_argument(
        "--eq-test", action="store_true", help="cut 1 kHz hard halfway through"
    )
    parser.add_argument(
        "--volume-test", action="store_true", help="halve the volume halfway"
    )
    return parser.parse_args()


def _station(arguments: argparse.Namespace) -> Station:
    """The station to play: the address given, else the directory's first."""
    if arguments.url:
        return Station(uuid="", name=arguments.url, url=arguments.url)
    directory = RadioDirectory(
        RadioBrowserTransport(), QtMirrorRecords(), time.monotonic, shuffled
    )
    found = directory.search(StationQuery(name=arguments.name))
    if not found:
        raise SystemExit(f"no station found for {arguments.name!r}")
    return found[0]


def main() -> int:
    arguments = _arguments()
    application = QCoreApplication(sys.argv[:1])
    try:
        station = _station(arguments)
    except DirectoryUnreachableError as error:
        print(f"the directory did not answer: {error}")
        return 1
    print(f"station: {station.name} | {station.codec} {station.bitrate}k")
    print(f"address: {station.stream_url}")
    playback = WasapiPlayback()
    playback.set_volume(arguments.volume)
    playback.set_visualising(True)
    radio = RadioPlayer(playback, LiveStations(connect))
    started = time.monotonic()
    try:
        report = radio.play(station)
    except PlaybackError as error:
        print(f"did not start: {error}")
        return 1
    print(
        f"started in {time.monotonic() - started:.2f} s: {report.mode.value}, "
        f"{report.sample_rate} Hz, {report.bit_depth} bit"
    )
    halfway = arguments.seconds / 2
    changed = False
    try:
        for second in range(arguments.seconds):
            time.sleep(REPORT_EVERY_S)
            if not changed and second + 1 >= halfway:
                changed = True
                if arguments.eq_test:
                    print(">>> equalizer: 1 kHz cut hard from now")
                    playback.set_equalisation(
                        Equalisation()
                        .with_band(CUT_BAND, MINIMUM_GAIN_DB)
                        .switched(True)
                    )
                if arguments.volume_test:
                    print(">>> volume halved from now")
                    playback.set_volume(arguments.volume * QUIETER)
            status = radio.status()
            title = status.now_playing.text if status.now_playing else "-"
            loudest = max(playback.levels)
            print(
                f"{second + 1:3d}s {status.state.value:12s} meter {loudest:.2f}"
                f" | {title}"
            )
    finally:
        radio.stop()
        playback.close()
        del application
    return 0


if __name__ == "__main__":
    sys.exit(main())
