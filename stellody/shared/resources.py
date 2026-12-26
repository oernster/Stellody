"""Locating the assets bundled beside the application.

The same code runs from a source checkout, from a compiled bundle and from a
Flatpak, so the assets directory is searched for rather than assumed.
"""

from __future__ import annotations

import pathlib
import sys

ASSETS_DIR = "assets"
WINDOW_ICON = "stellody_icon_256.png"
APPLICATION_ICON = "stellody.ico"
MODEL_LICENCE = "LICENSE-GPL-3.0.txt"
UI_LICENCE = "LICENSE-LGPL-3.0.txt"
THIRD_PARTY_NOTICES = "THIRD-PARTY-NOTICES.txt"
LIGHT_MODE_ICON = "light-mode.png"
DARK_MODE_ICON = "dark-mode.png"
CHOOSE_FOLDER_ICON = "choose-folder.png"
RESCAN_ICON = "rescan.png"
EXPAND_ICON = "expand.png"
COLLAPSE_ICON = "collapse.png"
INFO_ICON = "info.png"
PLAY_ICON = "play.png"
PAUSE_ICON = "pause.png"
STOP_ICON = "stop.png"
# Named for where they sit rather than for what they do, as the artwork is.
# The glyphs are the usual bar and triangle, so they mean previous and next.
PREVIOUS_ICON = "jump-left.png"
NEXT_ICON = "jump-right.png"
VOLUME_ICON = "volume.png"
SHUFFLE_ICON = "shuffle.png"
VIEW_ICON = "view.png"
MEDIUM_GRID_ICON = "medium-grid.png"
LARGE_GRID_ICON = "large-grid.png"
EXTRA_LARGE_GRID_ICON = "extra-large-grid.png"
DONATE_ICON = "donate.png"
LIBRARY_HEALTH_ICON = "library-health.png"
SEARCH_ICON = "search.png"
FILTER_ICON = "filter.png"
DISCOVER_ICON = "discover-new-music.png"
UNANSWERED_ICON = "unanswered-artists.png"
REPEAT_ICON = "repeat.png"
REPEAT_ONE_ICON = "repeat-1-track.png"
UNMUTE_ICON = "unmute.png"
# The cross laid over one of the three switches above to say it is off. It is
# artwork in its own right rather than a variant of each icon, so a change to
# the cross reaches all three without three files being redrawn.
NEGATIVE_ICON = "negative.png"
EQUALISER_ICON = "equalizer.png"
EXCLUSIVE_ICON = "exclusive-audio.png"
OUTPUT_DEVICE_ICON = "choose-audio-device.png"
VISUALISATIONS_ICON = "visualisations.png"
# Radio mode's way in and its way back share one place in the tray (Oliver's
# ruling, RADIO.md section 9): the radio, then the application's own mark.
RADIO_MODE_ICON = "radio-mode.png"
PLAYER_MODE_ICON = "application-icon.png"
# The flags sit in a folder of their own, the every-country tile among them.
# Each is named by its stem: the masters in `assets/` are PNG, while a build
# ships them as lossless WebP, the same pixels in about three quarters of the
# bytes (RADIO.md item 42). The shipped form is looked for first.
FLAGS_DIR = "flags"
SHIPPED_FLAG_SUFFIX = ".webp"
MASTER_FLAG_SUFFIX = ".png"
FLAG_SUFFIXES = (SHIPPED_FLAG_SUFFIX, MASTER_FLAG_SUFFIX)
WORLD_FLAG = "world"
# Which picture is which country, by the code the directory files a station's
# country under (`domain/radio_countries.py`). Named as the files are, two of
# them misspelt; the names a listener reads come from the domain's table.
FLAG_FILES = {
    "AU": "australia",
    "CA": "canada",
    "DE": "germany",
    "IN": "india",
    "IE": "ireland",
    "JM": "jamaica",
    "MY": "malaysia",
    "NL": "netherlands",
    "NZ": "new-zealand",
    "NG": "nigeria",
    "PH": "phillipines",
    "SG": "singapore",
    "ZA": "south-africe",
    "SE": "sweden",
    "AE": "united-arab-emirates",
    "GB": "united-kingdom",
    "US": "united-states",
}


def _roots() -> tuple[pathlib.Path, ...]:
    """Every directory an asset could reasonably be found under."""
    here = pathlib.Path(__file__).resolve()
    candidates = [here.parents[2], here.parents[1], here.parent]
    bundled = getattr(sys, "_MEIPASS", None)
    if bundled:
        candidates.append(pathlib.Path(bundled))
    candidates.append(pathlib.Path(sys.argv[0]).resolve().parent)
    return tuple(candidates)


def find_asset(name: str) -> pathlib.Path | None:
    """The bundled asset with this name; None when it cannot be located."""
    for root in _roots():
        for candidate in (root / ASSETS_DIR / name, root / name):
            if candidate.is_file():
                return candidate
    return None


def window_icon_path() -> pathlib.Path | None:
    """The PNG used for the window, the tray and the About badge."""
    return find_asset(WINDOW_ICON)


def application_icon_path() -> pathlib.Path | None:
    """The multi-size icon used for shortcuts and the taskbar."""
    return find_asset(APPLICATION_ICON)


def light_mode_icon_path() -> pathlib.Path | None:
    """The artwork for switching to the light appearance."""
    return find_asset(LIGHT_MODE_ICON)


def dark_mode_icon_path() -> pathlib.Path | None:
    """The artwork for switching to the dark appearance."""
    return find_asset(DARK_MODE_ICON)


def choose_folder_icon_path() -> pathlib.Path | None:
    """The artwork for choosing the music folder."""
    return find_asset(CHOOSE_FOLDER_ICON)


def search_icon_path() -> pathlib.Path | None:
    """The magnifier on the button that opens the search box."""
    return find_asset(SEARCH_ICON)


def filter_icon_path() -> pathlib.Path | None:
    """The artwork on the button that opens the genre filter."""
    return find_asset(FILTER_ICON)


def discover_icon_path() -> pathlib.Path | None:
    """The artwork on the button that opens the discovery dialog."""
    return find_asset(DISCOVER_ICON)


def unanswered_icon_path() -> pathlib.Path | None:
    """The artwork on the button listing whom a run could not answer for."""
    return find_asset(UNANSWERED_ICON)


def rescan_icon_path() -> pathlib.Path | None:
    """The artwork for rescanning the library."""
    return find_asset(RESCAN_ICON)


def info_icon_path() -> pathlib.Path | None:
    """The artwork for the About dialog."""
    return find_asset(INFO_ICON)


def play_icon_path() -> pathlib.Path | None:
    """The artwork for starting or resuming playback."""
    return find_asset(PLAY_ICON)


def pause_icon_path() -> pathlib.Path | None:
    """The artwork the play button wears while something is playing."""
    return find_asset(PAUSE_ICON)


def stop_icon_path() -> pathlib.Path | None:
    """The artwork for ending playback."""
    return find_asset(STOP_ICON)


def previous_icon_path() -> pathlib.Path | None:
    """The artwork for the track before this one."""
    return find_asset(PREVIOUS_ICON)


def next_icon_path() -> pathlib.Path | None:
    """The artwork for the track after this one."""
    return find_asset(NEXT_ICON)


def volume_icon_path() -> pathlib.Path | None:
    """The artwork for the volume control."""
    return find_asset(VOLUME_ICON)


def shuffle_icon_path() -> pathlib.Path | None:
    """The artwork for playing an album out of order."""
    return find_asset(SHUFFLE_ICON)


def expand_icon_path() -> pathlib.Path | None:
    """The artwork for opening every album in the list."""
    return find_asset(EXPAND_ICON)


def collapse_icon_path() -> pathlib.Path | None:
    """The artwork for closing every album in the list."""
    return find_asset(COLLAPSE_ICON)


def view_icon_path() -> pathlib.Path | None:
    """The artwork for switching between the list and album art."""
    return find_asset(VIEW_ICON)


def medium_grid_icon_path() -> pathlib.Path | None:
    """The artwork for moving the grid to medium sleeves."""
    return find_asset(MEDIUM_GRID_ICON)


def large_grid_icon_path() -> pathlib.Path | None:
    """The artwork for moving the grid to large sleeves."""
    return find_asset(LARGE_GRID_ICON)


def extra_large_grid_icon_path() -> pathlib.Path | None:
    """The artwork for moving the grid to extra large sleeves."""
    return find_asset(EXTRA_LARGE_GRID_ICON)


def donate_icon_path() -> pathlib.Path | None:
    """The artwork for the button that offers to buy the author a drink."""
    return find_asset(DONATE_ICON)


def library_health_icon_path() -> pathlib.Path | None:
    """The artwork for repairing what the library health report lists."""
    return find_asset(LIBRARY_HEALTH_ICON)


def repeat_icon_path() -> pathlib.Path | None:
    """The artwork for the repeat switch while it is off."""
    return find_asset(REPEAT_ICON)


def repeat_one_icon_path() -> pathlib.Path | None:
    """The artwork for holding one track, which carries its own numeral."""
    return find_asset(REPEAT_ONE_ICON)


def unmute_icon_path() -> pathlib.Path | None:
    """The artwork for the mute switch, struck through while silent."""
    return find_asset(UNMUTE_ICON)


def equaliser_icon_path() -> pathlib.Path | None:
    """The artwork for the button that opens the equalizer."""
    return find_asset(EQUALISER_ICON)


def output_device_icon_path() -> pathlib.Path | None:
    """The artwork for the button that opens the list of output devices."""
    return find_asset(OUTPUT_DEVICE_ICON)


def exclusive_icon_path() -> pathlib.Path | None:
    """The artwork for the switch between shared and exclusive output."""
    return find_asset(EXCLUSIVE_ICON)


def visualisations_icon_path() -> pathlib.Path | None:
    """The artwork for stepping the visualiser on to its next style."""
    return find_asset(VISUALISATIONS_ICON)


def negative_icon_path() -> pathlib.Path | None:
    """The cross that says a switch is off."""
    return find_asset(NEGATIVE_ICON)


def radio_mode_icon_path() -> pathlib.Path | None:
    """The artwork for leaving the library for Radio mode."""
    return find_asset(RADIO_MODE_ICON)


def player_mode_icon_path() -> pathlib.Path | None:
    """The artwork for going back from Radio mode to the library."""
    return find_asset(PLAYER_MODE_ICON)


def find_flag(stem: str) -> pathlib.Path | None:
    """The flag with this stem, shipped or master; None when neither is found."""
    for suffix in FLAG_SUFFIXES:
        found = find_asset(f"{FLAGS_DIR}/{stem}{suffix}")
        if found is not None:
            return found
    return None


def world_icon_path() -> pathlib.Path | None:
    """The artwork for showing the countries; also the every-country tile."""
    return find_flag(WORLD_FLAG)


def flag_path(code: str) -> pathlib.Path | None:
    """The flag of the country with this directory code; the world for none.

    None for a code no flag is drawn for, as for any asset not found.
    """
    if not code:
        return world_icon_path()
    stem = FLAG_FILES.get(code)
    if stem is None:
        return None
    return find_flag(stem)


def model_licence_path() -> pathlib.Path | None:
    """The GPL-3.0 text covering everything but the interface."""
    return find_asset(MODEL_LICENCE)


def ui_licence_path() -> pathlib.Path | None:
    """The LGPL-3.0 text covering the Qt layer."""
    return find_asset(UI_LICENCE)


def third_party_notices_path() -> pathlib.Path | None:
    """What each bundled library asks to have said, with its source."""
    return find_asset(THIRD_PARTY_NOTICES)
