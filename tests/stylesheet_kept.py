"""A stylesheet set on the application never outlives the test that set it.

Measured on 2026-12-20: the setup program's tests put its own stylesheet on
the one QApplication the suite shares, which is right for the setup program,
since it runs as a process of its own. Under xdist the next tests on that
worker inherited it. Its `QProgressBar` rule holds every bar to a 9 pixel
track, so the discovery bars came out 11 pixels tall against an 18 pixel line
of its font and `test_discovery_bar` failed whenever it followed one of them
onto the same worker. A probe after every test found the hand-over on three
workers in a single run; running the two files in one process failed three
times out of three.

Put back rather than cleared, so a test that sets a sheet on purpose is
judged on its own; restored only where it changed, since setting one
repolishes every widget alive.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from PySide6.QtWidgets import QApplication

NONE = ""


def _sheet() -> str:
    """The application's stylesheet; none where there is no application."""
    application = QApplication.instance()
    return NONE if application is None else application.styleSheet()


@contextmanager
def stylesheet_kept() -> Iterator[None]:
    """Whatever stylesheet the application had on the way in, on the way out."""
    before = _sheet()
    try:
        yield
    finally:
        application = QApplication.instance()
        if application is not None and application.styleSheet() != before:
            application.setStyleSheet(before)
