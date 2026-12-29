"""Being told by Windows itself, the moment its sound outputs change.

Qt's report of the outputs is not enough by itself. In the diary of 2026-12-28
headphones connected and were played through overnight with no move of the
default reported either then or when they went. Windows calls a registered
`IMMNotificationClient` as it makes the change, which is the word this passes
on (`OUTPUTS.md` FR-O23).

Windows calls on a thread of its own and waits for the answer, so nothing is
done there but telling: `told` must be safe on any thread and return at once,
which a queued Qt signal's emit is. A new default is passed on by identity;
any other change is passed on as None, for the outputs to be read afresh.

Windows only, over the plain COM of `endpoints.py`.
"""

from __future__ import annotations

import ctypes
from collections.abc import Callable
from ctypes import HRESULT, POINTER, WINFUNCTYPE, c_uint, c_ulong, c_void_p, c_wchar_p

from stellody.infrastructure.endpoints import (
    COINIT_APARTMENTTHREADED,
    E_MULTIMEDIA,
    E_RENDER,
    RPC_E_CHANGED_MODE,
    call,
    device_enumerator,
    release,
)

S_OK = 0
# The listener is never freed by a count reaching nought: this side owns it.
STILL_HELD = 1
# Places in the enumerator's table of methods.
REGISTER_CALLBACK = 6
UNREGISTER_CALLBACK = 7

# IMMNotificationClient's methods in table order, IUnknown's three first. A
# property key is handed over by reference on 64-bit Windows, being larger
# than a register; nothing here reads it.
_METHODS = (
    WINFUNCTYPE(HRESULT, c_void_p, c_void_p, POINTER(c_void_p)),
    WINFUNCTYPE(c_ulong, c_void_p),
    WINFUNCTYPE(c_ulong, c_void_p),
    WINFUNCTYPE(HRESULT, c_void_p, c_void_p, c_ulong),
    WINFUNCTYPE(HRESULT, c_void_p, c_void_p),
    WINFUNCTYPE(HRESULT, c_void_p, c_void_p),
    WINFUNCTYPE(HRESULT, c_void_p, c_uint, c_uint, c_wchar_p),
    WINFUNCTYPE(HRESULT, c_void_p, c_void_p, c_void_p),
)


class EndpointWatch:
    """Calls `told` for every change to the outputs until stopped."""

    def __init__(self, told: Callable[[str | None], None]) -> None:
        """Start listening. Raises OSError where Windows will not have it."""
        self._told = told
        # Everything Windows holds a pointer to is kept here as long as it may
        # be called: the methods, their table and the object naming the table.
        self._methods = tuple(
            kind(method)
            for kind, method in zip(
                _METHODS,
                (
                    self._query,
                    self._count,
                    self._count,
                    self._changed,
                    self._changed,
                    self._changed,
                    self._default_changed,
                    self._property_changed,
                ),
                strict=True,
            )
        )
        self._table = (c_void_p * len(self._methods))(
            *(ctypes.cast(method, c_void_p).value for method in self._methods)
        )
        self._object = c_void_p(ctypes.addressof(self._table))
        self.client = c_void_p(ctypes.addressof(self._object))
        self._enumerator: c_void_p | None = None
        # Left set up on this thread, since the listening outlasts the call.
        try:
            ctypes.oledll.ole32.CoInitializeEx(None, COINIT_APARTMENTTHREADED)
        except OSError as error:
            if error.winerror != RPC_E_CHANGED_MODE:
                raise
        enumerator = device_enumerator()
        try:
            call(enumerator, REGISTER_CALLBACK, self.client, argtypes=(c_void_p,))
        except OSError:
            release(enumerator)
            raise
        self._enumerator = enumerator

    def stop(self) -> None:
        """Stop listening; Windows calls nothing here once this returns."""
        enumerator, self._enumerator = self._enumerator, None
        if enumerator is None:
            return
        try:
            call(enumerator, UNREGISTER_CALLBACK, self.client, argtypes=(c_void_p,))
        finally:
            release(enumerator)

    def _query(self, this: int, _iid: int, answer) -> int:
        """Windows asks only for the interface it was handed."""
        answer[0] = this
        return S_OK

    def _count(self, _this: int) -> int:
        return STILL_HELD

    def _changed(self, *_what) -> int:
        """A device came, went, was enabled or was disabled."""
        self._told(None)
        return S_OK

    def _default_changed(
        self, _this: int, flow: int, role: int, device: str | None
    ) -> int:
        """The default moved; empty where no device is left to be it.

        Windows calls once for each role; the one music plays in is told.
        A microphone's is nothing to playback.
        """
        if flow == E_RENDER and role == E_MULTIMEDIA:
            self._told(device or "")
        return S_OK

    def _property_changed(self, *_what) -> int:
        """A name or a level, which moves nothing."""
        return S_OK
