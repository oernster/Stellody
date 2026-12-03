"""What the station view says about the station playing (RADIO.md FR-R80).

One line each, leaving out any it has nothing for: a station of the
listener's own carries a name and an address, so it shows its name alone. The
homepage is kept apart from the lines, since the view shows it as a link.
"""

from __future__ import annotations

from dataclasses import dataclass

from stellody.domain.radio import Station
from stellody.domain.radio_countries import FLAGGED_COUNTRIES
from stellody.domain.radio_filter import KBPS, capitalised
from stellody.domain.streaming import NowPlaying
from stellody.ui.radio_words import song_words

JOINED = ", "
NO_BITRATE = 0
# The countries the flags name, by code: their names are the short ones a
# listener says, where the directory's can be the long official form.
_COUNTRY_NAMES = {country.code: country.name for country in FLAGGED_COUNTRIES}


@dataclass(frozen=True, slots=True)
class StationDetails:
    """The view's lines from the top down; the homepage to link to."""

    lines: tuple[str, ...]
    homepage: str = ""


def _joined(*parts: str) -> str:
    """The parts that say something, one after another."""
    return JOINED.join(part for part in parts if part)


def _country(station: Station) -> str:
    """The country's name as the flags say it, else as the directory does."""
    return _COUNTRY_NAMES.get(station.countrycode.upper(), station.country)


def _format(station: Station) -> str:
    """The codec and bitrate the directory states."""
    rate = "" if station.bitrate <= NO_BITRATE else KBPS.format(kbps=station.bitrate)
    return _joined(station.codec, rate)


def station_details(station: Station, said: NowPlaying | None) -> StationDetails:
    """Everything known about `station`, with what it says is playing."""
    lines = (
        station.name,
        "" if said is None else song_words(said),
        _joined(_country(station), capitalised(station.language)),
        _joined(*(capitalised(tag) for tag in station.tags)),
        _format(station),
    )
    return StationDetails(
        lines=tuple(line for line in lines if line), homepage=station.homepage
    )
