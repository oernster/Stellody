"""Favourites and recently played, at Radio mode's left (RADIO.md 16).

Driven against a real window over a stand-in radio whose library is the real
`RadioLibrary` over a store held in memory, so what the sidebar shows is
checked against what is kept. The window is shown (offscreen), since where a
right click or a drop lands depends on the lists being laid out.
"""

from __future__ import annotations

import threading

import pytest
from PySide6.QtCore import QMimeData, QPointF, Qt
from PySide6.QtGui import QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit
from radio_support import StandInRadio, settled, station
from recording_player import RecordingPlayer
from tray_support import RememberingStore, build

from stellody.domain.streaming import StreamState
from stellody.shared import resources
from stellody.ui.radio_favourites import (
    ADD_FAVOURITE,
    PLAY_STATION,
    REMOVE,
    REMOVE_FAVOURITE,
    RENAME,
    STOP_STATION,
)
from stellody.ui.station_model import STATION_MIME

JAZZ, TALK, NEWS = station(1), station(2), station(3)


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


def names(listing) -> list[str]:
    lines = listing.lines
    return [lines.item(row).text() for row in range(lines.rowCount())]


def keep(window, radio, *stations) -> None:
    """Keep these as favourites in order; draw the sidebar."""
    for kept in stations:
        radio.library.add_favourite(kept)
    window.show_sidebar()
    QApplication.processEvents()


def in_grid(window, *stations) -> None:
    """Show these stations in the grid, as a country chosen would."""
    window.show_flags(False)
    window._stations.show_stations(stations, adding=False)
    QApplication.processEvents()


def centre(view, row: int):
    return view.visualRect(view.model().index(row, 0)).center()


def menu_words(window, view, row: int) -> list[str]:
    """Right click the line at `row`; the words the menu offers."""
    view.customContextMenuRequested.emit(centre(view, row))
    return [action.text() for action in window._station_menu.actions()]


def choose_line(window, view, row: int, words: str) -> None:
    """Right click the line at `row` and choose `words` from the menu."""
    view.customContextMenuRequested.emit(centre(view, row))
    menu = window._station_menu
    (line,) = [action for action in menu.actions() if action.text() == words]
    # The menu is drawn and gone before a line is chosen, as with a click.
    # Choosing with its showing still queued let that showing close an
    # editor the line had just opened (measured with Rename).
    QApplication.processEvents()
    menu.hide()
    QApplication.processEvents()
    line.trigger()
    QApplication.processEvents()


def drop(view, data: QMimeData, point) -> QDropEvent:
    """Drop `data` on the favourites at `point`; the event, to read back."""
    event = QDropEvent(
        QPointF(point),
        Qt.DropAction.CopyAction,
        data,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    view.dropEvent(event)
    QApplication.processEvents()
    return event


def dragged(view, row: int) -> QMimeData:
    """What dragging the line or tile at `row` of `view` carries."""
    return view.model().mimeData([view.model().index(row, 0)])


class TestShown:
    """FR-R59 and FR-R65."""

    def test_the_sidebar_stands_left_in_radio_mode_alone(self, made) -> None:
        window, _ = made
        sidebar = window._sidebar
        assert sidebar.isVisible()
        assert window._radio_page.layout().itemAt(0).widget() is sidebar
        assert sidebar.x() < window._radio_area.x()
        window.show_flags(False)
        assert sidebar.isVisible()
        window.leave_radio()
        assert not sidebar.isVisible()

    def test_favourites_wear_their_names_above_the_recent(self, made) -> None:
        window, radio = made
        keep(window, radio, JAZZ, TALK)
        radio.library.rename_favourite(JAZZ.uuid, "Mine")
        radio.library.record_play(NEWS, started_at=1.0, duration_s=1.0)
        window.show_sidebar()
        assert names(window._sidebar.favourites) == ["Mine", "Station 2"]
        assert names(window._sidebar.recent) == ["Station 3"]

    def test_a_logo_is_fetched_for_a_station_shown_only_there(self, made) -> None:
        window, radio = made
        logo = resources.radio_mode_icon_path()
        radio.logos[JAZZ.uuid] = logo
        keep(window, radio, JAZZ)
        settled(window)
        assert window._station_pictures.logos == {JAZZ.uuid: logo}

    def test_a_logo_held_is_not_asked_for_again(self, made) -> None:
        window, radio = made
        window._station_pictures.logos[JAZZ.uuid] = resources.radio_mode_icon_path()
        keep(window, radio, JAZZ, TALK)
        settled(window)
        assert TALK.uuid in radio.logos_asked
        assert JAZZ.uuid not in radio.logos_asked


class TestMenus:
    """FR-R60 and FR-R62."""

    def test_a_station_in_the_grid_is_kept_then_let_go(self, made) -> None:
        window, radio = made
        in_grid(window, JAZZ, TALK)
        grid = window._stations
        choose_line(window, grid, 1, ADD_FAVOURITE)
        assert [f.station for f in radio.library.favourites()] == [TALK]
        assert names(window._sidebar.favourites) == ["Station 2"]
        assert menu_words(window, grid, 1) == [PLAY_STATION, REMOVE_FAVOURITE]
        window._station_menu.hide()
        choose_line(window, grid, 1, REMOVE_FAVOURITE)
        assert radio.library.favourites() == ()

    def test_a_recent_station_can_be_kept(self, made) -> None:
        window, radio = made
        radio.library.record_play(NEWS, started_at=1.0, duration_s=1.0)
        window.show_sidebar()
        QApplication.processEvents()
        choose_line(window, window._sidebar.recent, 0, ADD_FAVOURITE)
        assert radio.library.is_favourite(NEWS.uuid)

    def test_a_favourite_offers_rename_and_remove(self, made) -> None:
        window, radio = made
        keep(window, radio, JAZZ, TALK)
        favourites = window._sidebar.favourites
        own = [words for words, _act in window.own_station_lines()]
        # Then, past a rule, adding a station and M3U (RADIO.md item 44).
        assert menu_words(window, favourites, 0) == [
            PLAY_STATION,
            RENAME,
            REMOVE,
            "",
            *own,
        ]
        window._station_menu.hide()
        choose_line(window, favourites, 0, REMOVE)
        assert [f.station for f in radio.library.favourites()] == [TALK]

    def test_play_starts_the_station_then_stop_stops_it(self, made) -> None:
        """FR-R75: the first line is what Play or Stop would do to it."""
        window, radio = made
        in_grid(window, JAZZ, TALK)
        grid = window._stations
        choose_line(window, grid, 1, PLAY_STATION)
        settled(window)
        assert radio.player.plays == [TALK]
        window._station_menu.hide()
        assert menu_words(window, grid, 1)[0] == STOP_STATION
        assert menu_words(window, grid, 0)[0] == PLAY_STATION
        window._station_menu.hide()
        choose_line(window, grid, 1, STOP_STATION)
        assert radio.player.state is StreamState.STOPPED

    def test_nothing_is_offered_off_the_recently_played(self, made) -> None:
        """The favourites offer adding a station there (item 44); this list
        has nothing to offer without a station."""
        window, radio = made
        radio.library.record_play(JAZZ, 0.0, 0.0)
        window.show_sidebar()
        recent = window._sidebar.recent
        recent.customContextMenuRequested.emit(recent.rect().bottomLeft())
        assert not window._station_menu.isVisible()

    @pytest.mark.parametrize(
        ("typed", "shown"), [("Smooth", "Smooth"), ("", "Station 1")]
    )
    def test_rename_edits_the_name_in_place(self, made, typed, shown) -> None:
        window, radio = made
        keep(window, radio, JAZZ)
        radio.library.rename_favourite(JAZZ.uuid, "Old")
        window.show_sidebar()
        QApplication.processEvents()
        favourites = window._sidebar.favourites
        choose_line(window, favourites, 0, RENAME)
        editor = favourites.findChild(QLineEdit)
        assert editor is not None
        editor.setText(typed)
        QTest.keyClick(editor, Qt.Key.Key_Return)
        # Twice: the redraw waits on a timer set while the first round runs.
        QApplication.processEvents()
        QApplication.processEvents()
        assert radio.library.favourites()[0].name == shown
        assert names(favourites) == [shown]


class TestDropping:
    """FR-R61."""

    def test_a_tile_dropped_on_a_favourite_lands_before_it(self, made) -> None:
        window, radio = made
        keep(window, radio, JAZZ, TALK)
        in_grid(window, NEWS)
        favourites = window._sidebar.favourites
        event = drop(favourites, dragged(window._stations, 0), centre(favourites, 0))
        assert event.isAccepted()
        assert event.dropAction() == Qt.DropAction.CopyAction
        assert names(favourites) == ["Station 3", "Station 1", "Station 2"]

    def test_a_favourite_dragged_down_moves_there(self, made) -> None:
        window, radio = made
        keep(window, radio, JAZZ, TALK, NEWS)
        favourites = window._sidebar.favourites
        below_last = favourites.visualRect(favourites.model().index(2, 0))
        point = below_last.center()
        point.setY(below_last.bottom())
        drop(favourites, dragged(favourites, 0), point)
        assert names(favourites) == ["Station 2", "Station 3", "Station 1"]

    def test_a_drop_below_every_line_goes_last(self, made) -> None:
        window, radio = made
        keep(window, radio, JAZZ)
        in_grid(window, TALK)
        favourites = window._sidebar.favourites
        drop(favourites, dragged(window._stations, 0), favourites.rect().bottomLeft())
        assert names(favourites) == ["Station 1", "Station 2"]

    def test_anything_but_a_station_is_refused(self, made) -> None:
        window, radio = made
        keep(window, radio, JAZZ)
        words = QMimeData()
        words.setText("not a station")
        event = drop(
            window._sidebar.favourites, words, centre(window._sidebar.favourites, 0)
        )
        assert not event.isAccepted()
        assert len(radio.library.favourites()) == 1

    def test_a_station_no_longer_shown_is_not_kept(self, made) -> None:
        window, radio = made
        keep(window, radio, JAZZ)
        gone = QMimeData()
        gone.setData(STATION_MIME, b"not-shown-anywhere")
        drop(window._sidebar.favourites, gone, centre(window._sidebar.favourites, 0))
        assert [f.station for f in radio.library.favourites()] == [JAZZ]

    def test_a_drag_carries_each_station_once(self, made) -> None:
        window, _ = made
        in_grid(window, JAZZ)
        index = window._stations.model().index(0, 0)
        data = window._stations.model().mimeData([index, index])
        assert bytes(data.data(STATION_MIME).data()).decode() == JAZZ.uuid

    def test_a_drag_only_ever_copies(self, made) -> None:
        """A move would have Qt take the dragged row out of its source."""
        window, _ = made
        for view in (window._stations, *window._sidebar.lists()):
            assert view.model().supportedDragActions() == Qt.DropAction.CopyAction


class TestPlaying:
    """FR-R63."""

    def test_a_favourite_chosen_plays(self, made) -> None:
        window, radio = made
        keep(window, radio, JAZZ)
        favourites = window._sidebar.favourites
        favourites.activated.emit(favourites.model().index(0, 0))
        settled(window)
        assert radio.player.plays == [JAZZ]

    def test_the_sidebar_s_highlight_is_in_hand_while_it_has_the_keys(
        self, made
    ) -> None:
        window, radio = made
        keep(window, radio, JAZZ)
        in_grid(window, TALK)
        window._stations.setCurrentIndex(window._stations.model().index(0, 0))
        favourites = window._sidebar.favourites
        favourites.setCurrentIndex(favourites.model().index(0, 0))
        favourites.setFocus()
        assert window.station_in_hand() == JAZZ
        window._stations.setFocus()
        assert window.station_in_hand() == TALK


class TestRecording:
    """FR-R64."""

    def test_a_play_is_recent_at_once_and_kept_with_its_length(self, made) -> None:
        window, radio = made
        window.play_station(JAZZ)
        settled(window)
        assert names(window._sidebar.recent) == ["Station 1"]
        (begun,) = radio.store.plays()
        assert begun.duration_s == 0.0
        window.stop_station()
        (ended,) = radio.store.plays()
        assert ended.played_at == begun.played_at
        assert ended.duration_s > 0.0

    def test_a_station_replaced_closes_the_one_before(self, made) -> None:
        window, radio = made
        window.play_station(JAZZ)
        settled(window)
        window.play_station(TALK)
        settled(window)
        first, second = radio.store.plays()
        assert first.duration_s > 0.0
        assert second.duration_s == 0.0
        assert names(window._sidebar.recent) == ["Station 2", "Station 1"]

    def test_a_station_stopped_while_connecting_is_not_recorded(self, made) -> None:
        window, radio = made
        radio.player.connecting = threading.Event()
        window.play_station(JAZZ)
        window.stop_station()
        radio.player.connecting.set()
        settled(window)
        assert radio.store.plays() == ()

    def test_quitting_keeps_how_long_the_station_played(self, made) -> None:
        window, radio = made
        window.play_station(JAZZ)
        settled(window)
        window.quit_application()
        (ended,) = radio.store.plays()
        assert ended.duration_s > 0.0
