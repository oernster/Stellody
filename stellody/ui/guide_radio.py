"""The guide's section on Radio mode: the way in, the way back, the flags.

Its own module, as discovery and backups are, since it describes a mode of the
window rather than one control on a strip. The words a control wears are read
from where the control reads them, never typed here a second time.
"""

from __future__ import annotations

from stellody.shared import resources
from stellody.ui.backup_words import spoken
from stellody.ui.guide_pictures import row
from stellody.ui.mode_buttons import (
    COUNTRIES_LABEL,
    PLAYER_MODE_LABEL,
    PLAYER_TOOLTIP,
    RADIO_MODE_LABEL,
    RADIO_TOOLTIP,
)


def radio_html() -> str:
    """How Radio mode is reached, what it shows and how to get back."""
    return (
        "<h3>Radio mode</h3>"
        + row(
            resources.radio_mode_icon_path(),
            spoken(RADIO_MODE_LABEL),
            f"{RADIO_TOOLTIP.lower()}. It sits at the far left of the "
            "tray along the top; pressing it stops what is playing and puts "
            "the countries up. A "
            "discovery search still running is stopped first, once you say "
            "so; say no and you stay where you are, still searching. The "
            "tray keeps only what the radio can use: there is no search, "
            "shuffle, repeat, exclusive output, previous or next, since a "
            "station is live. Play and Stop are the whole of the transport.",
        )
        + row(
            resources.player_mode_icon_path(),
            spoken(PLAYER_MODE_LABEL),
            f"{PLAYER_TOOLTIP.lower()}, in the same place. The station stops "
            "and the library comes back exactly as you left it: the same "
            "view, the same album open, the same search.",
        )
        + row(
            resources.world_icon_path(),
            spoken(COUNTRIES_LABEL),
            "shows a flag for each country, each named beneath, at the art "
            "size chosen on the strip along the foot; the world tile comes "
            "first. It wears the cross while the flags are up, since a press "
            "then puts them away; it waits until you have chosen a country or "
            "a station is playing. "
            "The same entries are under View on the menu bar.",
        )
        + "<p>Click a flag to see that country's stations, the most popular "
        "first; more arrive as you scroll down. A station shows its logo once "
        "it has been fetched and its initials until then. Press Enter or "
        "double click one to play it; Play starts the one highlighted. Space "
        "plays the station in hand and stops it while it plays. The foot of "
        "the window names the station with what it says is playing.</p>"
        "<p>While a station plays it fills the window: its logo and its name "
        "with what is playing, its country and language, its genres, its "
        "codec and bitrate; its homepage is a link. The globe shows the flags "
        "again; click the station's name at the foot or choose Go to playing "
        "station on the View menu to come back. Stop returns you to what you "
        "were looking at. The bar along the foot counts how long you have "
        "listened, since a broadcast has no length to move along.</p>"
        "<p>The sidebar at the left holds your favourites, with the stations "
        "you played most recently beneath them. Right click a station to play "
        "or stop it and to add it to your favourites; drag it onto them "
        "instead and it stays at the place you dropped it; drag a favourite "
        "to move it. Right click a favourite to rename it or remove it. A "
        "station in the sidebar plays the same way as one in the grid.</p>"
        "<p>Right click the favourites (or open the File menu) to add a "
        "station of your own by its stream address or to export your "
        "favourites as an M3U playlist and import one. A station of your own "
        "is never counted with the directory; removing it from your "
        "favourites forgets it. A station that has not started the last few "
        "times it was played is drawn faint, with a note saying it may be "
        "offline; it stays where it is and plays as before.</p>"
        "<p>In Radio mode Filter narrows the stations rather than the library: "
        "choose a language, a genre, a codec or a lowest bitrate and every "
        "country you choose shows only the stations that match, until you "
        "clear it. The lists are the directory's own, the most used first. "
        "The button stays down while a filter is on; your library's filter "
        "is waiting as you left it when you go back.</p>"
    )
