"""Rings belong to controls; the ring follows reading order.

Two independent checks, because neither alone catches the defect class: the
stylesheet must not name a pane or an item view as a ring target; no pane may
appear in the toolkit's own focus chain.
"""

from __future__ import annotations

import re

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QPushButton, QTreeView
from ring_support import RING_WALK, build_ring_window, ring_rules

from stellody.ui.theme import Mode, stylesheet
from stellody.ui.volume import DEFAULT_PERCENT

# A Qt class selector matches every SUBCLASS, so naming one of these reaches
# every scroll area, list, table and label in the application.
CONTAINER_SELECTORS = (
    "*",
    "QWidget",
    "QFrame",
    "QAbstractScrollArea",
    "QScrollArea",
    "QGroupBox",
    "QStackedWidget",
    "QSplitter",
    "QTabWidget",
)
# An item view needs no ring at all: focusing one already paints its current
# row, so a rectangle round the whole view outlines everything and selects
# nothing, which is what a click below the last row used to do.
ITEM_VIEWS = ("QTreeView", "QListView", "QTableView", "QListWidget", "QTreeWidget")
# The one sanctioned zero-size stop: the neutral start the main window opens on.
NEUTRAL_START = "NeutralStart"
# The enabled stops on the top tray, ahead of the library: radio, filter,
# search, discover, theme and help. The four transport buttons sit
# between search and discover and are disabled with nothing playing, so they
# are not stops at all. The search box is not one either while it is closed,
# since Qt skips a hidden stop; opening it adds a seventh. Radio mode's way
# back and the world are hidden in Player mode, so neither is a stop here.
# Choosing the folder, what the library is drawn as and the sound controls
# used to be counted here; all three sit on the bottom strip.
TOP_TRAY_STOPS = 6


@pytest.fixture
def window(application: QApplication):
    """The real main window, built as both ring suites build it."""
    yield from build_ring_window(application)


@pytest.mark.parametrize("mode", tuple(Mode))
def test_no_pane_is_named_as_a_ring_target(mode: Mode) -> None:
    for selector, _block in ring_rules(stylesheet(mode)):
        for container in CONTAINER_SELECTORS:
            bare = re.search(rf"(^|[\s,]){re.escape(container)}[:\s,]", selector)
            assert not bare, f"{container} named as a ring target in {selector!r}"


@pytest.mark.parametrize("mode", tuple(Mode))
def test_an_item_view_wears_no_ring_in_any_state(mode: Mode) -> None:
    """Its current row is the indicator, so the view itself needs nothing.

    A rule on the view's ROWS is that indicator rather than a ring round the
    view, so a selector reaching only `::item` is not the fault this guards
    against: the discovery results ring their current row, ruled by Oliver on
    2026-09-17, since a row with a tick box shows nothing else.
    """
    for selector, _block in ring_rules(stylesheet(mode)):
        if selector.endswith("::item"):
            continue
        for view in ITEM_VIEWS:
            assert view not in selector, f"{view} given a ring in {selector!r}"


def test_a_row_rule_does_not_excuse_a_ring_round_the_view() -> None:
    """The exemption above reaches a row and nothing wider, proved by planting."""
    planted = "QTreeWidget#ResultsList:focus { border: 2px solid #00ff00; }"
    selectors = [selector for selector, _block in ring_rules(planted)]
    assert selectors == ["QTreeWidget#ResultsList"]
    assert not selectors[0].endswith("::item")


def test_no_pane_appears_in_the_windows_focus_chain(
    application: QApplication, window
) -> None:
    """Walk the toolkit's own chain, so the answer is what a real Tab reaches."""
    seen: set[int] = set()
    for _ in range(RING_WALK):
        window.focusNextChild()
        current = application.focusWidget()
        if current is None or id(current) in seen:
            break
        seen.add(id(current))
        if current.objectName() == NEUTRAL_START:
            continue
        assert current.focusPolicy() != 0
        assert not (
            type(current).__name__ == "QWidget"
            and current.objectName() != NEUTRAL_START
        ), "a plain container reached the focus chain"


def test_no_picture_button_takes_the_focus_on_a_press(
    application: QApplication, window
) -> None:
    """A press must not leave a ring behind it. Reported 2026-09-08.

    Qt gives a button StrongFocus, which takes focus on a click as well as on
    Tab, so pressing one left the green ring on it with the pointer nowhere
    near: on an icon button the ring reads as a rectangle laid over the
    artwork. The ring belongs to the keyboard, so these are Tab stops that a
    press cannot light.

    Every button in both trays rather than the one that was reported, since
    they are all built by one function and the next report would be about
    whichever other one somebody pressed.
    """
    buttons = [
        button
        for button in window.findChildren(QPushButton)
        if button.objectName() == "TrayButton"
    ]
    assert buttons, "no picture buttons were found to check"
    for button in buttons:
        assert button.focusPolicy() == Qt.FocusPolicy.TabFocus, button.toolTip()


def test_the_menu_bar_is_the_first_stop(application: QApplication, window) -> None:
    """Somebody reaching for the keyboard should find File before a button.

    Qt gives a menu bar NO focus at all by default, measured: it answers Alt
    and F10 and nothing else, so Tab used to land on the first tray button and
    the menus could not be reached by Tab from anywhere.
    """
    assert window.menuBar().focusPolicy() is Qt.FocusPolicy.TabFocus
    window.focusNextChild()
    assert application.focusWidget() is window.menuBar()
    first = next(action.text() for action in window.menuBar().actions())
    assert first == "&File"


def test_the_ring_follows_reading_order(application: QApplication, window) -> None:
    """The tray is drawn above the library, so Tab must reach it first."""
    order = []
    seen: set[int] = set()
    for _ in range(RING_WALK):
        window.focusNextChild()
        current = application.focusWidget()
        if current is None or id(current) in seen:
            break
        seen.add(id(current))
        order.append(current)
    buttons = [w for w in order if isinstance(w, QPushButton)]
    trees = [w for w in order if isinstance(w, QTreeView)]
    assert trees, "the library is a stop"
    # The disabled controls are not stops: the four transport buttons with
    # nothing playing, plus the repair control that is not built yet. The ring
    # must not stall on a dead one.
    tips = [button.toolTip() for button in buttons]
    # The size button is disabled over the list; Qt skips a disabled stop,
    # so it is deliberately absent from this order. What the library is drawn
    # as now sits on the bottom strip after the errands rather than in the tray
    # above, so the ring reaches it there.
    assert tips == [
        "Listen to internet radio",
        "Filter the library",
        "Search the library",
        "Discover music the library does not hold",
        "Switch to the light appearance",
        "Help",
        "Buy the author a drink (opens your browser)",
        "Choose music folder",
        "Rescan the library",
        "Switch to album art",
        "Choose how the visualiser draws",
        f"Volume {DEFAULT_PERCENT}%",
        "Mute",
        "Choose the output device",
        "Take the device exclusively, for the track untouched",
        "Shape what is heard",
        "Turn shuffle on",
        "Repeat mode",
    ]
    top = buttons[:TOP_TRAY_STOPS]
    bottom = buttons[TOP_TRAY_STOPS:]
    assert order.index(trees[0]) > order.index(top[-1]), "the tray comes first"
    assert order.index(trees[0]) < order.index(bottom[0]), "the strip comes after"
    assert order[-1] is bottom[-1], "the bottom strip is the last thing reached"
    # Each tray is its own row, so an x comparison across the two would be
    # comparing different rows. Each is read on its own, where left to right
    # is the reading order.
    for row, name in ((top, "top tray"), (bottom, "bottom strip")):
        centres = [w.mapTo(window, w.rect().center()).x() for w in row]
        assert centres == sorted(centres), f"the {name}'s stops run left to right"
