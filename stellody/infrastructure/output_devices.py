"""Noticing that the system has moved its sound output somewhere else.

Two things were measured on the reference machine on 2026-09-14, with
headphones connected after Stellody had started:

- PortAudio lists the devices once, when it starts. A process left running
  went on naming the headphones as the default for as long as it ran, while a
  brand new process named the speakers the moment Windows switched. Asking
  PortAudio for its default on every stream is therefore not enough by itself;
  its list has to be taken again first.
- Qt does notice. `QMediaDevices.audioOutputsChanged` fired within a second of
  every switch, in both directions, though twice for each one. It also fires
  for a change to the device LIST, which need not move the default at all.

Qt's word is not relied on alone. On Windows the change is heard from
Windows itself (`endpoint_watch.py`) and both the default and the list are
read from Windows rather than from what Qt keeps (`OUTPUTS.md` FR-O23). Both
reports reach `notice`, which answers each change once.

So a move is reported only when the default device's identity differs from the
last one seen. That turns two signals into one; a device arriving that is not
the default turns into none. Each move says whether the default it left has
left the list as well: a device arriving carries the music on, one leaving
pauses it (`OUTPUTS.md` FR-O15).

Windows moves the default BEFORE the headphones it left are gone from the
list: by 0.28 s in the diary and Windows' log of 2026-12-28. A move to a
device that has not just arrived is therefore announced at once (`settling`)
and named a moment later, when the one left has gone or stayed (FR-O24).

A change to the list itself is reported separately (`listed`), once for each
different set of devices, so the output list a listener chooses from is kept
current with no relaunch (`OUTPUTS.md` FR-O13). Either kind of change leaves
PortAudio's list out of date, since PortAudio knows only what it listed when it
last looked: a device connected since then cannot be opened until it looks
again.

Taking the list again closes every stream PortAudio has open, so it is done
only where none is: on the way into opening a stream, which the engine reaches
once the previous stream is closed; or when the window asks which rates the new
device takes exclusively while nothing is loaded.
"""

from __future__ import annotations

import atexit
import sys
from collections.abc import Callable

import sounddevice
from PySide6.QtCore import QObject, Qt, QTimer, Signal, Slot
from PySide6.QtMultimedia import QMediaDevices

from stellody.domain.outputs import OutputDevice
from stellody.domain.playback import OutputReport, OutputRequest
from stellody.infrastructure import output
from stellody.infrastructure.output_list import (
    NamedOpener,
    listed_outputs,
    named_rates,
    open_named,
)

# How long a device being left is given to leave the list. Measured at 0.28 s,
# so this leaves room without a listener's own switch waiting long.
SETTLE_MS = 500
# How long after joining the list a device is one that has just arrived.
ARRIVAL_MS = 5000
NO_DEFAULT = b""

# Told of a change: the new default's identity, else None where the change
# was not to the default.
Told = Callable[[str | None], None]
# Starts calling `told` on every change; answers how to stop, if it started.
Watch = Callable[[Told], Callable[[], None] | None]


def watch_system(told: Told) -> Callable[[], None] | None:
    """Have Windows call `told` on every change; None where it will not.

    Where there is no Windows to ask, Qt's report is what there is.
    """
    if sys.platform != output.WINDOWS:
        return None
    from stellody.infrastructure.endpoint_watch import EndpointWatch

    try:
        return EndpointWatch(told).stop
    except OSError:
        return None


def rescan() -> None:
    """Have PortAudio list the devices again, closing any stream it holds."""
    sounddevice._terminate()
    sounddevice._initialize()


def default_output_id() -> bytes:
    """The identity of the system's default output; empty with none.

    Asked of Windows itself there, of Qt elsewhere.
    """
    if sys.platform == output.WINDOWS:
        from stellody.infrastructure import endpoints

        try:
            return endpoints.default_endpoint_id().encode()
        except OSError:
            return NO_DEFAULT
    return bytes(QMediaDevices.defaultAudioOutput().id().data())


def output_ids() -> tuple[bytes, ...]:
    """The identity of every output device, as the system lists them."""
    return tuple(device.identity.encode() for device in listed_outputs())


class OutputDevices(QObject):
    """Says when the outputs change; opens the next stream where they went."""

    # True when the default left behind is no longer listed.
    changed = Signal(bool)
    listed = Signal()
    # The default has moved; `changed` follows once it is clear why.
    settling = Signal()
    # Emitted on Windows' thread, delivered on this object's.
    _told = Signal(object)

    def __init__(
        self,
        opener: NamedOpener = open_named,
        refresh: Callable[[], None] = rescan,
        default_id: Callable[[], bytes] = default_output_id,
        parent: QObject | None = None,
        rates: Callable[[OutputDevice | None], tuple[int, ...] | None] = named_rates,
        output_ids: Callable[[], tuple[bytes, ...]] = output_ids,
        listing: Callable[[], tuple[OutputDevice, ...]] = listed_outputs,
        watch: Watch = watch_system,
    ) -> None:
        super().__init__(parent)
        self._listing = listing
        self._opener = opener
        self._refresh = refresh
        self._default_id = default_id
        self._rates = rates
        self._output_ids = output_ids
        self._known = default_id()
        self._known_list = output_ids()
        # Whether anything has changed since PortAudio's list was last taken.
        self._moved = False
        # The last answer about exclusive rates, with the device it was about;
        # None until asked and again after every change.
        self._answered: tuple[OutputDevice | None, tuple[int, ...] | None] | None = None
        self._devices = QMediaDevices(self)
        self._devices.audioOutputsChanged.connect(self.notice)
        # The devices that have just joined the list.
        self._arrived: set[bytes] = set()
        self._arriving = self._timer(ARRIVAL_MS, self._arrived.clear)
        # The default being left while it is not yet clear why.
        self._leaving: bytes | None = None
        self._settle = self._timer(SETTLE_MS, self.settled)
        self._told.connect(self.hear, Qt.ConnectionType.QueuedConnection)
        stop = watch(self._told.emit)
        if stop is not None:
            # Before the signal it emits goes, whichever way that comes.
            self.destroyed.connect(lambda: stop())
            atexit.register(stop)

    def _timer(self, after_ms: int, due: Callable[[], None]) -> QTimer:
        """A timer that calls `due` once, `after_ms` from each start."""
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.setInterval(after_ms)
        timer.timeout.connect(due)
        return timer

    def outputs(self) -> tuple[OutputDevice, ...]:
        """The devices a listener chooses from, as the system lists them now."""
        return self._listing()

    @Slot(object)
    def hear(self, default: str | None) -> None:
        """Take the system's own word of a change, on this thread.

        A new default arrives named, so it is not asked for again: each
        question to Windows takes 5 ms (measured 2026-12-29).
        """
        self._report(self._default_id() if default is None else default.encode())

    @Slot()
    def notice(self) -> None:
        """Look again, for a report that says only that something changed."""
        self._report(self._default_id())

    def _report(self, now: bytes) -> None:
        """Report each different change once: the default moving, the list."""
        listing = self._output_ids()
        if listing != self._known_list:
            joined = set(listing) - set(self._known_list)
            if joined:
                self._arrived |= joined
                self._arriving.start()
            self._known_list = listing
            self._moved = True
            self.listed.emit()
        if now != self._known:
            if self._leaving is None:
                self._leaving = self._known
            self._known = now
            self._moved = True
            if self._leaving in listing and now not in self._arrived:
                self._settle.start()
                self.settling.emit()
                return
            self.settled()
        elif self._leaving is not None and self._leaving not in listing:
            self.settled()

    @Slot()
    def settled(self) -> None:
        """Say what the move was: the default left is listed still or not."""
        self._settle.stop()
        leaving, self._leaving = self._leaving, None
        if leaving is not None:
            self.changed.emit(leaving not in self._known_list)

    def open_output(
        self, request: OutputRequest, device: OutputDevice | None = None
    ) -> tuple[sounddevice.OutputStream, OutputReport, str]:
        """Open a stream, taking PortAudio's list again first after a move."""
        self._take_the_list_again()
        return self._opener(request, device)

    def exclusive_rates(
        self, device: OutputDevice | None, stream_open: bool
    ) -> tuple[int, ...] | None:
        """Which rates the device takes exclusively, kept until the output moves.

        Each answer is six questions to the driver, so it is kept; the window
        asks only when the output or the song changes (OUTPUTS.md FR-O22).
        After a move the list is taken again
        first, since until then PortAudio still means the old device; that
        closes any stream open, so with one open the answer is None, unknown,
        until the next stream opens and takes the list itself. Unknown stands
        nothing down, which is the safe direction to be wrong in.
        """
        if self._moved and stream_open:
            return None
        self._take_the_list_again()
        if self._answered is None or self._answered[0] != device:
            self._answered = (device, self._rates(device))
        return self._answered[1]

    def _take_the_list_again(self) -> None:
        """Have PortAudio list the devices again, where a move says it must."""
        if self._moved:
            self._refresh()
            self._moved = False
            self._answered = None
