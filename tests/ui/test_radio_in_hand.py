"""The station in hand wears the ring, wherever it was chosen (RADIO.md item 38).

Reported by Oliver: the ring followed the pointer alone, so it went out the
moment the pointer left for Play at the top, leaving nothing to say which
station Play would start. The window is shown (offscreen), since a click and
the ring both depend on the lists being laid out.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from radio_support import (
    StandInRadio,
    centre,
    in_grid,
    keep,
    ring_pixels,
    settled,
    station,
)
from recording_player import RecordingPlayer
from tray_support import RememberingStore, build

from stellody.ui.theme import palette_for

JAZZ, TALK = station(1), station(2)


@pytest.fixture
def made(application: QApplication):
    """A shown window in Radio mode over a stand-in radio, closed afterwards."""
    radio = StandInRadio()
    window = build(RememberingStore(), RecordingPlayer(), radio=radio)
    window.show()
    window.enter_radio()
    yield window, radio
    settled(window)
    window.close()


def click(view, row: int) -> None:
    """A left click on the line or tile at `row`."""
    QTest.mouseClick(
        view.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        centre(view, row),
    )


def test_a_favourite_clicked_keeps_the_ring_for_play(made) -> None:
    window, radio = made
    keep(window, radio, JAZZ, TALK)
    favourites = window._sidebar.favourites
    click(favourites, 0)
    QTest.mouseMove(window._tray.play_button)
    QApplication.processEvents()
    ring = palette_for(window.theme_mode).ring
    assert ring_pixels(favourites, ring, 0) > ring_pixels(favourites, ring, 1)


def test_one_station_wears_the_ring_at_a_time(made) -> None:
    window, radio = made
    keep(window, radio, JAZZ)
    in_grid(window, TALK)
    grid, favourites = window._stations, window._sidebar.favourites
    click(grid, 0)
    click(favourites, 0)
    assert favourites.selectionModel().hasSelection()
    assert not grid.selectionModel().hasSelection()
    assert not window._sidebar.recent.selectionModel().hasSelection()


def test_play_at_the_top_starts_the_favourite_clicked(made) -> None:
    """The station ringed is the one played, whatever the grid holds."""
    window, radio = made
    keep(window, radio, JAZZ)
    in_grid(window, TALK)
    window._stations.setCurrentIndex(window._stations.model().index(0, 0))
    click(window._sidebar.favourites, 0)
    window._show_transport()
    QTest.mouseClick(window._tray.play_button, Qt.MouseButton.LeftButton)
    settled(window)
    assert radio.player.plays == [JAZZ]
