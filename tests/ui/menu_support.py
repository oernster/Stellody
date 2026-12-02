"""Reading the menu bar the way a person meets it: what it offers, in what state.

Shared by the Player mode sweep and the Radio mode one, so both ask the bar
the same question.
"""

from __future__ import annotations


def entries(window) -> dict[str, bool]:
    """Every entry the bar offers with the state it is in, keyed by its label.

    Each menu is told it is about to show first, because two entries work out
    what they can do at that moment rather than keeping it up to date. Reading
    them without that would report yesterday's answer. A hidden entry is not
    offered, so it is left out.
    """
    found: dict[str, bool] = {}
    for top in window.menuBar().actions():
        if top.menu() is not None:
            found.update(_swept(top.menu()))
    return found


def _swept(menu) -> dict[str, bool]:
    """One menu's entries, then those of every menu opening off it."""
    menu.aboutToShow.emit()
    found: dict[str, bool] = {}
    for action in menu.actions():
        if action.isSeparator() or not action.isVisible():
            continue
        found[action.text().replace("&", "")] = action.isEnabled()
        if action.menu() is not None:
            found.update(_swept(action.menu()))
    return found
