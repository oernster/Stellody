"""Choosing a flag with the mouse, as a listener does (RADIO.md FR-R50).

The suite chose a country by calling the window's handler directly, so it
stayed green while a single click on a flag did nothing in the running
window (reported by Oliver on 2026-12-02). These press the real tile.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from radio_support import StandInRadio, ring_pixels, settled, station
from recording_player import RecordingPlayer
from tray_support import RememberingStore, build

from stellody.domain.radio import StationQuery
from stellody.domain.radio_countries import flag_tiles
from stellody.ui.theme import palette_for

BRITAIN = next(country for country in flag_tiles() if country.code == "GB")


@pytest.fixture
def made(application: QApplication):
    """A shown window in Radio mode with the flags up; closed afterwards."""
    radio = StandInRadio()
    window = build(RememberingStore(), RecordingPlayer(), radio=radio)
    window.show()
    window.enter_radio()
    application.processEvents()
    yield window, radio, application
    settled(window)
    window.close()


def _tile_centre(grid, row: int) -> QPoint:
    """Where the tile at `row` is drawn, scrolled into view first."""
    where = grid.model().index(row, 0)
    grid.scrollTo(where)
    return grid.visualRect(where).center()


def test_a_single_click_on_a_flag_shows_its_stations(made) -> None:
    window, radio, _ = made
    radio.pages[("GB", 0)] = (station(1),)
    grid = window._flags
    QTest.mouseClick(
        grid.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        _tile_centre(grid, flag_tiles().index(BRITAIN)),
    )
    settled(window)
    assert radio.asked == [StationQuery(countrycode="GB")]
    assert not window.showing_flags


def test_a_second_choice_of_one_press_asks_nothing(made) -> None:
    """A style activating on a single click sends `clicked` and `activated`."""
    window, radio, _ = made
    where = window._flags.model().index(flag_tiles().index(BRITAIN), 0)
    window._country_chosen(where)
    window._country_chosen(where)
    settled(window)
    assert radio.asked == [StationQuery(countrycode="GB")]


def test_a_right_click_on_a_flag_chooses_nothing(made) -> None:
    window, radio, _ = made
    grid = window._flags
    QTest.mouseClick(
        grid.viewport(),
        Qt.MouseButton.RightButton,
        Qt.KeyboardModifier.NoModifier,
        _tile_centre(grid, flag_tiles().index(BRITAIN)),
    )
    settled(window)
    assert radio.asked == []
    assert window.showing_flags


def test_a_click_between_flags_chooses_nothing(made) -> None:
    window, radio, _ = made
    grid = window._flags
    last = grid.visualRect(grid.model().index(len(flag_tiles()) - 1, 0))
    beyond = QPoint(grid.viewport().width() - 1, grid.viewport().height() - 1)
    assert not last.contains(beyond)
    QTest.mouseClick(
        grid.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        beyond,
    )
    settled(window)
    assert radio.asked == []


HOVERED_ROW = 1


def test_a_hovered_flag_is_ringed(made) -> None:
    """Measured in the drawing: the ring appears round the tile pointed at."""
    from stellody.ui.theme import palette_for

    window, _, application = made
    grid = window._flags
    ring = palette_for(window.theme_mode).ring
    grid.scrollTo(grid.model().index(HOVERED_ROW, 0))
    QTest.mouseMove(window._tray, QPoint(1, 1))
    application.processEvents()
    before = ring_pixels(grid, ring, HOVERED_ROW)
    QTest.mouseMove(grid.viewport(), _tile_centre(grid, HOVERED_ROW))
    application.processEvents()
    assert ring_pixels(grid, ring, HOVERED_ROW) > before


class TestTheGlobe:
    """Disabled until a country has been chosen (RADIO.md FR-R74)."""

    def test_it_waits_for_a_country(self, made) -> None:
        window, _, _ = made
        assert not window._tray.modes.world_button.isEnabled()
        assert not window._countries_action.isEnabled()

    def test_a_country_chosen_offers_it(self, made) -> None:
        window, radio, _ = made
        radio.pages[("GB", 0)] = (station(1),)
        window.show_country(BRITAIN)
        settled(window)
        assert window._tray.modes.world_button.isEnabled()
        assert window._countries_action.isEnabled()
        window.toggle_flags()
        assert window.showing_flags
        assert window._tray.modes.world_button.isEnabled()


def test_a_clicked_station_keeps_the_ring_once_the_pointer_leaves(made) -> None:
    """The station in hand stays ringed while the pointer goes to Play.

    Reported by Oliver: the ring followed the pointer alone, so it went out
    the moment the pointer left for Play at the top.
    """
    window, radio, application = made
    radio.pages[("GB", 0)] = (station(1), station(2))
    window.show_country(BRITAIN)
    settled(window)
    grid = window._stations
    QTest.mouseClick(
        grid.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        _tile_centre(grid, 0),
    )
    QTest.mouseMove(window._tray.play_button)
    application.processEvents()
    assert grid.currentIndex().row() == 0
    ring = palette_for(window.theme_mode).ring
    assert ring_pixels(grid, ring, 0) > ring_pixels(grid, ring, 1)


def test_hovered_flags_and_stations_wear_the_ring() -> None:
    """The sheet gives a hovered tile the ring a hovered control wears."""
    from stellody.ui.theme import Mode, palette_for, stylesheet

    sheet = stylesheet(Mode.DARK)
    ring = palette_for(Mode.DARK).ring
    for grid in ("FlagGrid", "StationGrid"):
        rule = f"QListView#{grid}::item:hover"
        assert rule in sheet, grid
        assert ring in sheet[sheet.index(rule) :].split("}")[0], grid
