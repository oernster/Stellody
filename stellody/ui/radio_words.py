"""What the foot says about the radio (RADIO.md FR-R53, FR-R56, FR-R58).

One home for every sentence Radio mode writes along the foot, so the name of
a station reads the same way whichever path put it there. Shaped like the
library's own line (`now_playing.py`): what is playing, then who by.
"""

from __future__ import annotations

from stellody.application.radio_playing import RadioStatus
from stellody.domain.radio import Station
from stellody.domain.streaming import StreamState

CONNECTING = "Connecting to {name}"
RECONNECTING = "Reconnecting to {name}"
PLAYING_STATION = "Playing: {name}"
PLAYING_TITLE = "Playing: {title}, {artist} on {name}"
PLAYING_TEXT = "Playing: {text} on {name}"
ENDED = "{name} stopped: {reason}"
LOOKING = "Looking for stations in {country}"
NONE_FOUND = "No stations found in {country}"
UNREACHABLE = "The radio directory could not be reached: {reason}"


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
    if said.artist:
        return PLAYING_TITLE.format(title=said.title, artist=said.artist, name=name)
    return PLAYING_TEXT.format(text=said.text, name=name)
