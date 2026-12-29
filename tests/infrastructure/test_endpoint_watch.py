"""Hearing from Windows itself that the outputs changed. `OUTPUTS.md` FR-O23.

The registration here is the real one. No test may move the machine's default,
so the call Windows would make is made through the same table of methods, from
another thread as Windows makes it.
"""

from __future__ import annotations

import sys
import threading
from ctypes import c_uint, c_ulong, c_void_p, c_wchar_p

import pytest
from PySide6.QtTest import QSignalSpy

from stellody.domain.outputs import OutputDevice
from stellody.infrastructure.output_devices import OutputDevices, watch_system

if sys.platform != "win32":
    pytest.skip("Windows' own notifications", allow_module_level=True)

from stellody.infrastructure import endpoint_watch, endpoints
from stellody.infrastructure.endpoint_watch import EndpointWatch

STATE_CHANGED = 3
DEFAULT_CHANGED = 6
PROPERTY_CHANGED = 7
E_CAPTURE = 1
E_CONSOLE = 0
SPEAKERS = "speakers"
DEVICE_GONE = 8
REACH_MS = 2000


@pytest.fixture
def heard():
    """What was told, with the thread it was told on; the watch telling it."""
    told: list[tuple[str | None, int]] = []
    watch = EndpointWatch(lambda default: told.append((default, threading.get_ident())))
    yield told, watch
    watch.stop()


def _from_windows_thread(watch: EndpointWatch, method: int, *args, argtypes) -> None:
    calling = threading.Thread(
        target=lambda: endpoints.call(watch.client, method, *args, argtypes=argtypes)
    )
    calling.start()
    calling.join()


def _default_moves(
    watch: EndpointWatch,
    flow: int = endpoints.E_RENDER,
    role: int = endpoints.E_MULTIMEDIA,
    device: str | None = SPEAKERS,
) -> None:
    _from_windows_thread(
        watch,
        DEFAULT_CHANGED,
        flow,
        role,
        device,
        argtypes=(c_uint, c_uint, c_wchar_p),
    )


def test_a_move_of_the_default_is_told_on_the_calling_thread(heard) -> None:
    told, watch = heard
    _default_moves(watch)
    ((default, thread),) = told
    assert default == SPEAKERS
    assert thread != threading.get_ident()


def test_one_move_is_told_once_though_windows_calls_for_each_role(heard) -> None:
    told, watch = heard
    _default_moves(watch, role=E_CONSOLE)
    assert told == []


def test_no_device_left_to_be_the_default_is_told_as_empty(heard) -> None:
    told, watch = heard
    _default_moves(watch, device=None)
    assert [default for default, _thread in told] == [""]


def test_a_microphone_becoming_the_default_is_not(heard) -> None:
    told, watch = heard
    _default_moves(watch, E_CAPTURE)
    assert told == []


def test_a_device_going_is_told(heard) -> None:
    told, watch = heard
    _from_windows_thread(
        watch, STATE_CHANGED, None, DEVICE_GONE, argtypes=(c_void_p, c_ulong)
    )
    assert [default for default, _thread in told] == [None]


def test_a_renamed_device_is_not(heard) -> None:
    told, watch = heard
    _from_windows_thread(
        watch, PROPERTY_CHANGED, None, None, argtypes=(c_void_p, c_void_p)
    )
    assert told == []


def test_stopping_twice_is_stopping_once(heard) -> None:
    _told, watch = heard
    watch.stop()
    watch.stop()


def test_windows_default_is_one_of_the_devices_it_lists() -> None:
    try:
        default = endpoints.default_endpoint_id()
    except OSError:
        pytest.skip("this machine has no sound output")
    assert default in {device.identity for device in endpoints.render_endpoints()}


def test_a_refusal_leaves_qt_to_report(monkeypatch) -> None:
    def refuses(*_args):
        raise OSError("not today")

    monkeypatch.setattr(endpoint_watch, "device_enumerator", refuses)
    assert watch_system(lambda _default: None) is None


def test_the_word_reaches_the_watcher_without_qts(application) -> None:
    """The whole path: Windows' call, its thread, the report of the move."""
    watches: list[EndpointWatch] = []

    def watching(told):
        watches.append(EndpointWatch(told))
        return watches[0].stop

    devices = OutputDevices(
        refresh=lambda: None,
        default_id=lambda: b"headphones",
        output_ids=lambda: (b"speakers",),
        listing=lambda: (OutputDevice(identity="speakers", name="Speakers"),),
        watch=watching,
    )
    moved = QSignalSpy(devices.changed)
    _default_moves(watches[0])
    assert moved.count() == 0, "it is carried to this thread, not handled on theirs"
    assert moved.wait(REACH_MS)
    assert moved.at(0) == [True]
    watches[0].stop()
