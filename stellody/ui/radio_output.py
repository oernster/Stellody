"""A station and the sound output: held, let go of or moved with it.

`RADIO.md` FR-R73, FR-R83 and FR-R84. The library and the radio play through
one engine, one at a time. Each answers for the stream it opened: the
transport leaves a station alone, so what a move of the output does to one is
all here.
"""

from __future__ import annotations

from PySide6.QtCore import Slot

from stellody.domain.streaming import StreamState
from stellody.ui.settings_keys import STATUS_TIMEOUT_MS

DEVICE_WENT_MESSAGE = (
    "The sound output went, so the station stopped. Press play to listen again."
)


class RadioOutput:
    """The window's half of a station following the output. Mixed into it."""

    def hold_station_while_settling(self) -> None:
        """Silence a station on the default while a move shows what it was.

        `station_output_moved` follows within half a second and says which it
        was (FR-R84).
        """
        if self._radio is not None and self._transport.output_choice.follows_default:
            self._radio.player.hold()

    def station_output_moved(self, left: bool) -> None:
        """Let a station go with the default it was on, else take it along.

        Held as the output settled, no write of it fails when the device goes,
        so the engine never says so; the move itself has to (FR-R84). One on a
        device the listener named is not on the default either way.
        """
        if self._radio is None:
            return
        if not left:
            if self._transport.output_choice.follows_default:
                self.follow_output()
        elif self._transport.device_in_use is None:
            self._say_if_let_go(self._radio.player.let_go())

    def follow_output(self) -> None:
        """Take the station playing to where the output now is (FR-R73).

        Asked wherever the library's track would be reopened in place: a
        device chosen, the chosen one back, a new default followed. One still
        connecting opens there anyway; one stopped stays stopped. The move is
        connecting again, so the foot says so meanwhile and a Stop holds.
        """
        if self._radio is None or self._starting.running:
            return
        player = self._radio.player
        if player.status().state is StreamState.STOPPED:
            return
        self._connecting = player.station
        self._stop_asked = False
        self._starting.start(
            player.reconnect, self._station_moved, self._station_refused
        )
        self._show_transport()

    def _station_moved(self, _report: object) -> None:
        """The same listen on another device; nothing more to record."""
        self._connecting = None
        if self._stop_asked:
            self._radio.player.stop()
        self._show_transport()

    @Slot()
    def output_lost(self) -> None:
        """The device the sound was going to went away (FR-R83).

        A station on it is disconnected and reads as stopped, so Play is
        offered for it at once. It stays in hand and in view: one press plays
        it again wherever the output now is, with no Stop and no trip to the
        flags first. Nothing starts by itself. A library track is already held
        where it was by the engine; its buttons are redrawn all the same.
        """
        self._note("the stream's sound output went away")
        if self._radio is not None:
            self._say_if_let_go(self._radio.player.let_go_of_a_lost_device())
        self._show_transport()

    def _say_if_let_go(self, let_go: bool) -> None:
        """Close the play and say why the station stopped, where one did."""
        if let_go:
            self.end_play_record()
            self.statusBar().showMessage(DEVICE_WENT_MESSAGE, STATUS_TIMEOUT_MS)
