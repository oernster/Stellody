"""The music is held while a move of the default shows what it was.

`OUTPUTS.md` FR-O24. Windows moves the default before the headphones it left
are gone from the list (0.28 s, 2026-12-28). Carried on at once, that music
would reach the speakers without a press, which FR-O11 forbids.
"""

from __future__ import annotations

from recording_player import RecordingPlayer
from transport_support import album_of, track

from stellody.application.transport import Transport
from stellody.domain.outputs import OutputChoice, OutputDevice
from stellody.domain.playback import PlaybackState

SPEAKERS = OutputDevice(identity="{speakers}", name="Speakers")


def playing() -> tuple[Transport, RecordingPlayer]:
    player = RecordingPlayer()
    transport = Transport(player)
    transport.outputs_listed((SPEAKERS,))
    first = track(1)
    transport.play_album(album_of(first, track(2)), first)
    player.calls.clear()
    return transport, player


def test_the_music_stops_at_once() -> None:
    transport, player = playing()
    transport.output_settling()
    assert player.calls == ["pause"]


def test_the_poll_does_not_take_the_hold_for_an_ending() -> None:
    transport, player = playing()
    transport.output_settling()
    player.finished = True
    assert transport.advance_if_finished() is False


def test_the_old_default_staying_carries_the_music_on() -> None:
    transport, player = playing()
    transport.output_settling()
    assert transport.output_switched() is False
    assert "load" in player.calls
    assert transport.state is PlaybackState.PLAYING


def test_the_old_default_going_leaves_it_paused_and_says_so() -> None:
    transport, player = playing()
    transport.output_settling()
    assert transport.output_moved() is True
    assert player.calls == ["pause"]
    transport.toggle()
    assert player.calls[1] == "load"
    assert transport.state is PlaybackState.PLAYING


def test_a_track_the_listener_paused_stays_paused() -> None:
    transport, _player = playing()
    transport.toggle()
    transport.output_settling()
    assert transport.output_switched() is False
    assert transport.state is PlaybackState.PAUSED


def test_a_press_meanwhile_is_obeyed() -> None:
    transport, _player = playing()
    transport.output_settling()
    transport.toggle()
    assert transport.state is PlaybackState.PLAYING
    transport.output_switched()
    assert transport.state is PlaybackState.PLAYING


def test_music_on_a_named_device_is_left_alone() -> None:
    transport, player = playing()
    transport.choose_output(OutputChoice(SPEAKERS.identity, SPEAKERS.name))
    player.calls.clear()
    transport.output_settling()
    assert player.calls == []


def test_a_stream_already_lost_is_left_as_it_is() -> None:
    transport, player = playing()
    player.interrupted = True
    transport.output_settling()
    assert player.calls == []
