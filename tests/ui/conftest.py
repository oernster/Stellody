"""No window outliving the test that made it.

The QApplication itself is the whole suite's, in `tests/conftest.py`.

Closing a window is not destroying it. A window left for the garbage collector
is destroyed at whatever moment Python next collects it, which is typically
inside the NEXT test: measured as an access violation in setStyleSheet, which
repaints every widget the application knows about and walked into a half
destroyed one. Five runs in six.

So every top level widget is destroyed here, deterministically, between tests,
with the threads it owns waited out first: `window_teardown.py` says why.
Qt is never mocked; this only makes its lifetimes match the tests'.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication
from window_teardown import destroy_windows


@pytest.fixture(autouse=True)
def _no_window_outlives_its_test(application: QApplication):
    """Destroy anything left on screen once a test is done with it."""
    yield
    destroy_windows(application)
