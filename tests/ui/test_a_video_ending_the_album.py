"""A video that ends the album hands the library area back.

With nothing after it the transport lets the device go and keeps the queue
where it is, so the video is still the track in hand though nothing is playing
it. Reported by Oliver on 2026-12-26: its last frame held the library area and
pressing Back was the only way out.
"""

from __future__ import annotations

import pytest
from picture_support import make_window, reached, track_index
from PySide6.QtWidgets import QApplication
from recording_player import RecordingPlayer

from stellody.domain.playback import RepeatMode

VIDEO_ROW = 1


@pytest.fixture
def player() -> RecordingPlayer:
    return RecordingPlayer()


@pytest.fixture
def window(application: QApplication, player: RecordingPlayer):
    """A window with a picture service over the fake port."""
    return make_window(application, player)


def showing_the_picture(window) -> bool:
    """Whether the picture has the library's area."""
    return window._library.currentWidget() is window.picture_surface


def play_the_video(window, player: RecordingPlayer) -> None:
    """Start the video ending the album, then let it get under way."""
    window.activate(track_index(window, VIDEO_ROW))
    reached(player, 1234)
    window._poll_transport()
    window._tick_picture()
    assert showing_the_picture(window)


def play_it_out(window, player: RecordingPlayer) -> None:
    """Say the track has ended, as the device would, then let the poll ask."""
    player.finished = True
    window._poll_transport()


class TestTheAlbumEndingOnAVideo:
    def test_the_list_comes_back(self, window, player) -> None:
        listed = window._library.currentWidget()
        play_the_video(window, player)
        play_it_out(window, player)
        assert window._library.currentWidget() is listed
        assert not window.picture_surface.has_picture

    def test_the_sleeves_come_back(self, window, player) -> None:
        window.toggle_view()
        sleeves = window._library.currentWidget()
        play_the_video(window, player)
        play_it_out(window, player)
        assert window._library.currentWidget() is sleeves
        assert window.showing_covers

    def test_the_whole_window_comes_back(self, window, player) -> None:
        play_the_video(window, player)
        window.fill_window_with_picture()
        play_it_out(window, player)
        assert not window.picture_fills_window
        assert window._tray.isVisible()

    def test_a_view_chosen_while_it_played_is_kept(self, window, player) -> None:
        """The ending does not undo a choice made since the video began."""
        play_the_video(window, player)
        window.toggle_view()
        assert window.showing_covers
        play_it_out(window, player)
        assert window.showing_covers

    def test_playing_it_again_shows_it_again(self, window, player) -> None:
        play_the_video(window, player)
        play_it_out(window, player)
        window.toggle_playback()
        window._poll_transport()
        assert showing_the_picture(window)

    def test_repeating_it_keeps_the_picture(self, window, player) -> None:
        """Playing on is not an ending, so the area is not given up."""
        play_the_video(window, player)
        window._transport.set_repeat(RepeatMode.ONE)
        play_it_out(window, player)
        assert showing_the_picture(window)


def test_pressing_stop_gives_the_area_back_too(window, player) -> None:
    """Stopped is stopped, whoever did it."""
    play_the_video(window, player)
    window.stop_playback()
    window._poll_transport()
    assert not showing_the_picture(window)
