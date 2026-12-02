"""The two strips, built with every press wired to what the window does.

Assembly only, as `window_parts.py` is: the tray along the top and the strip
along the foot each take a long list of the window's own handlers, so saying
which press reaches which handler is kept apart from the window module, which
is left to say what the window IS.
"""

from __future__ import annotations

from stellody.ui.bottom_tray import BottomTray
from stellody.ui.toolbar import LibraryTray


def build_top_tray(window) -> LibraryTray:
    """The tray along the top, every button reaching the window's handler."""
    return LibraryTray(
        window,
        choose_folder=window.choose_folder,
        toggle_theme=window.toggle_theme,
        help_menu=window._help_menu,
        open_filter=window.open_filter,
        open_discovery=window.open_discovery,
        toggle_search=window.toggle_search,
        search_changed=window.search_changed,
        search_again=window.search_again,
        previous_track=window.previous_track,
        toggle_playback=window.toggle_playback,
        stop_playback=window.stop_playback,
        next_track=window.next_track,
        enter_radio=window.enter_radio,
        leave_radio=window.leave_radio,
        toggle_flags=window.toggle_flags,
    )


def build_bottom_tray(window) -> BottomTray:
    """The strip along the foot, every button reaching the window's handler."""
    return BottomTray(
        window,
        toggle_shuffle=window.toggle_shuffle,
        toggle_repeat=window.toggle_repeat,
        open_donation=window.open_donation,
        rescan=window.rescan,
        repair_library=window.repair_library,
        toggle_view=window.toggle_view,
        toggle_cover_size=window.toggle_cover_size,
        open_equaliser=window.show_equaliser,
        toggle_mute=window.toggle_mute,
        toggle_exclusive=window.toggle_exclusive,
        set_volume=window.set_volume,
        read_levels=lambda: window._transport.levels,
    )
