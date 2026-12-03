"""Starting and ending a run, around the window the composition root builds.

The composition root is two modules (Oliver's ruling): `composition.py` wires
infrastructure to the UI and builds the window; this one runs it. It gives the
application its identity, takes the single-instance claim, opens the store,
shows the window, then puts everything away when the event loop ends. Like
`composition.py`, it sits above the layer boundaries on purpose; nothing else
in the package may reach both sides.
"""

from __future__ import annotations

import os
import sys
import traceback

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from stellody.composition import build_window
from stellody.infrastructure import (
    detached,
    diary,
    instance,
    qt_messages,
    staged_restore,
    switch_reset,
    window_reset,
)
from stellody.infrastructure.held_memory import FileCatalogueMemory, warm_memory
from stellody.infrastructure.opening import open_store
from stellody.infrastructure.paths import data_location, database_path
from stellody.infrastructure.startup_log import clear, report_failure
from stellody.infrastructure.unwinding import left_with
from stellody.shared import resources
from stellody.shared.startup import starts_hidden
from stellody.shared.version import APP_AUTHOR, APP_NAME, __version__
from stellody.ui.fresh_start import forget_for_a_fresh_install
from stellody.ui.geometry import forget_window
from stellody.ui.interface_scale import use_interface_scale
from stellody.ui.native_windows import keep_siblings_plain
from stellody.ui.tips import show_tips_quickly

# What a second launch returns once it has asked the running copy to show
# itself: it did what was wanted, so it is not a failure.
ALREADY_RUNNING = 0


def configure(application: QApplication) -> None:
    """Give the application its identity, its icon and its quick tooltips."""
    show_tips_quickly(application)
    application.setApplicationName(APP_NAME)
    # The display name is deliberately NOT set. Reported by Oliver on
    # 2026-09-09: the results screen wore an em dash in its title bar on Linux
    # and nowhere else. Qt's Linux platform plugins hand every window title to
    # `QPlatformWindow::formatWindowTitle`, which joins the title to the
    # display name with an em dash, so setting it made Qt write a character
    # this project bans into a title no source file here contains. The Windows
    # plugin does not append it, which is why it showed on one platform only,
    # and the main window escaped because Qt skips a title equal to the name.
    # Nothing else read the display name; the application name still carries
    # the identity.
    application.setApplicationVersion(__version__)
    application.setOrganizationName(APP_AUTHOR)
    application.setQuitOnLastWindowClosed(False)
    icon_path = resources.application_icon_path() or resources.window_icon_path()
    if icon_path is not None:
        application.setWindowIcon(QIcon(str(icon_path)))


def main(argv: list[str] | None = None) -> int:
    """Start Stellody, in the tray when the sign-in entry asked for that."""
    clear()
    try:
        return _start(argv)
    except Exception:
        report_failure(traceback.format_exc())
        raise


def _start(argv: list[str] | None = None) -> int:
    """Everything main does, with the reporting wrapped around it."""
    arguments = list(sys.argv if argv is None else argv)
    # Before the application, so a complaint made while it is being built is
    # written down too. A packaged copy has no console for these to reach.
    qt_messages.listen()
    diary.note(f"launched with {arguments[1:]}")
    # Before the application, since Qt reads the scale as it is built.
    use_interface_scale(os.environ)
    keep_siblings_plain()
    application = QApplication(arguments)
    configure(application)
    only = instance.SingleInstance()
    if not only.take():
        # Somebody asked for Stellody while it was already running, which
        # means the window they cannot see rather than a second copy of it.
        diary.note("another copy holds the claim, so asking it to come forward")
        answered = only.ask()
        diary.note(f"the ask was answered: {answered}; leaving")
        return ALREADY_RUNNING
    diary.note("took the claim, so this is the copy that runs")
    # Before the store opens, which is the only moment the files are free.
    restored = staged_restore.apply(data_location())
    store, set_aside = open_store(database_path())
    if switch_reset.take(data_location()):
        forget_for_a_fresh_install(store)
    # Setup names the screen it was on after a fresh install, a repair or a
    # reinstall; the window opens maximised there, whatever size was left.
    afresh = window_reset.take(data_location())
    if afresh is not None:
        forget_window(store)
    recall = FileCatalogueMemory()
    window = build_window(store, application.quit, diary.note, recall)
    if afresh is not None:
        placed = window.open_on(afresh.name, afresh.origin)
        diary.note(f"opened afresh where setup was, screen found: {placed}")
    # Starting hidden is only honoured while there is a tray to restore from,
    # else the user would be left with nothing on screen at all.
    asked_to_hide = starts_hidden(arguments)
    diary.note(f"asked to start hidden: {asked_to_hide}; tray: {window.tray_active}")
    if not (asked_to_hide and window.tray_active):
        diary.note("showing the window because this launch was not a quiet one")
        window.show()
    else:
        diary.note("staying in the tray, as this launch asked")
    # Launch reads the store and nothing else. Scanning on startup reached for
    # the music folder every time the application opened, which on a large
    # library is felt; nobody asked for it by starting the application.
    window.load_remembered()
    # Read now, while nothing is playing, rather than on the first press of
    # Discover, when reading it starves the sound device. FileCatalogueMemory.
    warm_memory(recall, diary.note)
    window.warm_discovery()
    if restored is not None:
        window.report_restore(restored.backup, restored.safety, restored.failure)
    if set_aside is not None:
        window.report_library_set_aside(set_aside)
    listening = only.listen(window.restore_for_channel)
    diary.note(f"listening on the activation channel: {listening}")
    code = application.exec()
    diary.note(f"the event loop ended with {code}")
    recall.keep()
    diary.note("catalogue memory kept")
    store.close()
    diary.note("store closed")
    only.release()
    # Only now: a copy started while the claim was held would leave at once.
    if window.restart_asked:
        diary.note(f"started again: {detached.start_again(arguments[0])}")
    diary.note(f"claim released; leaving with {code}")
    return left_with(code, window)
