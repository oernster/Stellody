"""The waveform under the position line in Radio mode.

A station is live: it has no shape and no end, so the bar draws a flat line
from the moment Radio mode opens. The library's highlight and the track just
stopped are both still there underneath, which is exactly why the bar must not
ask them while the radio is showing. Back in Player mode it follows them again.

The shapes service is stood in for. Qt is not.
"""

from __future__ import annotations

from PySide6.QtCore import QModelIndex
from PySide6.QtWidgets import QApplication
from radio_support import StandInRadio
from recording_player import RecordingPlayer
from tray_support import RememberingStore, album, build

from stellody.domain.waveform import Envelope
from stellody.ui.row_text import Column

SHAPE = Envelope(levels=(0.2, 0.9, 0.4))


class KeptShapes:
    """Every track has been measured before, so nothing decodes."""

    def remembered(self, source) -> Envelope | None:
        return SHAPE

    def measured(self, source, cancelled=None, progress=None) -> Envelope | None:
        return SHAPE


def _window():
    return build(
        RememberingStore(), RecordingPlayer(), shapes=KeptShapes(), radio=StandInRadio()
    )


def _highlight(window) -> None:
    """Put the highlight on the first track, as arrowing on to it would."""
    window._tree.expandAll()
    parent = window._model.index(0, Column.TITLE, QModelIndex())
    window._tree.setCurrentIndex(window._model.index(0, Column.TITLE, parent))


def _drawn(window) -> Envelope | None:
    return window._position_bar.slider._shape


class TestEnteringRadioMode:
    def test_a_highlighted_track_leaves_no_shape_behind(
        self, application: QApplication
    ) -> None:
        window = _window()
        try:
            _highlight(window)
            assert _drawn(window) == SHAPE, "the premise: it was drawn"
            window.enter_radio()
            window.follow_shape()
            assert _drawn(window) is None
        finally:
            window.close()

    def test_the_track_that_was_playing_leaves_no_shape_behind(
        self, application: QApplication
    ) -> None:
        window = _window()
        try:
            window.play_album(album())
            window.follow_shape()
            assert _drawn(window) == SHAPE, "the premise: it was drawn"
            window.enter_radio()
            window.follow_shape()
            assert _drawn(window) is None
        finally:
            window.close()

    def test_the_flat_line_is_there_without_waiting_for_the_poll(
        self, application: QApplication
    ) -> None:
        """The poll beats four times a second; the change is the press's."""
        window = _window()
        try:
            window._transport_timer.stop()
            _highlight(window)
            window.enter_radio()
            assert _drawn(window) is None
        finally:
            window.close()

    def test_the_library_play_count_goes_with_the_shape(
        self, application: QApplication
    ) -> None:
        """It sits on the same bar and follows the same highlight."""
        window = _window()
        try:
            window._transport_timer.stop()
            played = album()
            window.count_play(played, played.tracks[0])
            _highlight(window)
            window.follow_plays()
            assert window._position_bar.plays.text(), "the premise: it was said"
            window.enter_radio()
            assert window._position_bar.plays.text() == ""
        finally:
            window.close()


class TestLeavingRadioMode:
    def test_the_highlighted_track_is_drawn_again(
        self, application: QApplication
    ) -> None:
        window = _window()
        try:
            window._transport_timer.stop()
            _highlight(window)
            window.enter_radio()
            window.leave_radio()
            assert _drawn(window) == SHAPE
        finally:
            window.close()

    def test_the_highlighted_play_count_is_said_again(
        self, application: QApplication
    ) -> None:
        window = _window()
        try:
            window._transport_timer.stop()
            played = album()
            window.count_play(played, played.tracks[0])
            _highlight(window)
            window.enter_radio()
            window.leave_radio()
            assert window._position_bar.plays.text() == "1 play"
        finally:
            window.close()
