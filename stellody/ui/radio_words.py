"""What the foot says about the radio (RADIO.md FR-R53, FR-R56, FR-R58, FR-R69).

One home for every sentence Radio mode writes along the foot, so the name of
a station reads the same way whichever path put it there. Shaped like the
library's own line (`now_playing.py`): what is playing, then who by.
"""

from __future__ import annotations

from stellody.application.radio_playing import RadioStatus
from stellody.domain.radio import Station
from stellody.domain.streaming import NowPlaying, StreamState

CONNECTING = "Connecting to {name}"
RECONNECTING = "Reconnecting to {name}"
PLAYING_STATION = "Playing: {name}"
PLAYING_SONG = "Playing: {song} on {name}"
SONG = "{title}, {artist}"
ENDED = "{name} stopped: {reason}"
LOOKING = "Looking for stations in {country}"
NONE_FOUND = "No stations found in {country}"
NONE_MATCH = "No stations in {country} match the filter: {asked}"
LISTS_UNREACHABLE = "The filter's lists could not be fetched: {reason}"
UNREACHABLE = "The radio directory could not be reached: {reason}"


def song_words(said: NowPlaying) -> str:
    """What a stream says is playing: the title then who by, else as said."""
    if said.artist:
        return SONG.format(title=said.title, artist=said.artist)
    return said.text


def none_found(country: str, asked: str) -> str:
    """Nothing to show for a country: naming the filter where one is on."""
    if asked:
        return NONE_MATCH.format(country=country, asked=asked)
    return NONE_FOUND.format(country=country)


def station_line(status: RadioStatus, connecting: Station | None) -> str:
    """The foot's line for the radio; nothing while no station is in play."""
    if connecting is not None:
        return CONNECTING.format(name=connecting.name)
    station = status.station
    if station is None or status.state is StreamState.STOPPED:
        return ""
    name = station.name
    if status.state is StreamState.FAILED:
        return ENDED.format(name=name, reason=status.reason)
    if status.state is StreamState.RECONNECTING:
        return RECONNECTING.format(name=name)
    if status.state is StreamState.CONNECTING:
        return CONNECTING.format(name=name)
    said = status.now_playing
    if said is None:
        return PLAYING_STATION.format(name=name)
    return PLAYING_SONG.format(song=song_words(said), name=name)
