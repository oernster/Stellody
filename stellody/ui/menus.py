"""The menu bar and the dialogs its entries open.

Kept apart from the window because they are a different kind of thing: the
window assembles the application and holds what it is made of, while this is
one long list of what a person can ask for. The two grow for different reasons
and neither should have to be read to change the other.

Every entry here repeats something a picture button already offers, so the
menus add reach rather than capability.
"""

from __future__ import annotations

from PySide6.QtCore import Slot
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QFileDialog, QMainWindow, QMenu

from stellody.domain.health import LibraryIssue
from stellody.shared import resources
from stellody.shared.version import APP_NAME, DONATE_URL
from stellody.ui.dialogs import AboutDialog, LicenceDialog
from stellody.ui.equaliser import EqualiserDialog
from stellody.ui.guide import GuideDialog
from stellody.ui.health import HealthDialog
from stellody.ui.layout_advice import LayoutAdviceDialog
from stellody.ui.links import open_externally
from stellody.ui.repairing import RepairDialog
from stellody.ui.settings_keys import SETTING_ROOT, STATUS_TIMEOUT_MS


class Menus:
    """The window's half of offering everything it can be asked for."""

    def show_nesting_actions(self, usable: bool) -> None:
        """Offer expanding and collapsing only where there is nesting to open.

        The sleeves are a flat grid of albums with nothing inside them, so in
        that view both entries sat there looking live and did nothing at all.
        That is the one thing this application's own rule forbids: a control
        that cannot act says so rather than staying quiet about it, which is
        why every button that cannot be pressed wears a ring saying so.
        """
        self._expand_action.setEnabled(usable)
        self._collapse_action.setEnabled(usable)

    def _build_menus(self) -> None:
        """The whole menu bar.

        The bar itself is put in place by the window's constructor, before
        anything can ask Qt for one and get a plain bar instead.
        """
        file_menu = self.menuBar().addMenu("&File")
        self._choose_action = menu_action(
            file_menu, self, "Choose &music folder...", self.choose_folder
        )
        self._rescan_action = menu_action(file_menu, self, "&Rescan", self.rescan)
        self._add_backup_actions(file_menu)
        self._mirror_file(file_menu)
        self._add_own_station_actions(file_menu)
        file_menu.addSeparator()
        self._forget_close_action = menu_action(
            file_menu, self, "&Ask again when I close", self.forget_close_choice
        )
        file_menu.aboutToShow.connect(self._show_whether_a_choice_is_remembered)
        file_menu.addSeparator()
        menu_action(file_menu, self, "&Quit", self.quit_application)

        self._build_edit_menu()

        view_menu = self.menuBar().addMenu("&View")
        self._mirror_mode(view_menu)
        view_menu.addSeparator()
        self._light_action = menu_action(
            view_menu, self, "&Light appearance", self.use_light, checkable=True
        )
        self._dark_action = menu_action(
            view_menu, self, "&Dark appearance", self.use_dark, checkable=True
        )
        view_menu.addSeparator()
        self._mirror_view(view_menu)
        view_menu.addSeparator()
        view_menu.addAction(self.go_to_playing_action)
        view_menu.addSeparator()
        self._descending_action = menu_action(
            view_menu, self, "Sort &Z to A", self.toggle_order, checkable=True
        )
        view_menu.addSeparator()
        # Through the toggle beside the heading rather than at the tree, so
        # the arrow there cannot be left offering to do what the menu has
        # just done.
        self._expand_action = menu_action(
            view_menu, self, "&Expand all", self.expanding.open_all
        )
        self._collapse_action = menu_action(
            view_menu, self, "&Collapse all", self.expanding.shut_all
        )

        sound_menu = self.menuBar().addMenu("&Sound")
        menu_action(sound_menu, self, "&Equalizer...", self.show_equaliser)
        self._mirror_sound(sound_menu)

        self._build_control_menu()

        self.menuBar().addMenu(self._help_menu)

    def _build_help_menu(self) -> QMenu:
        """The one Help menu, dropped from the bar and from the tray's button.

        One menu rather than two built alike. They were two once, the tray's
        a shorter list worded differently; Oliver asked on 2026-09-16 for
        the button to offer what the menu offers: sharing the menu itself is
        what keeps the two from drifting apart again.

        Built before the tray, which is handed it, so it is ready before the
        bar it also belongs to.
        """
        help_menu = QMenu("&Help", self)
        menu_action(help_menu, self, "&Guide...", self.show_guide)
        help_menu.addSeparator()
        menu_action(help_menu, self, "Library &health...", self.show_health)
        help_menu.addSeparator()
        menu_action(
            help_menu, self, "&Model licence (GPL-3.0)", self.show_model_licence
        )
        menu_action(help_menu, self, "&UI licence (LGPL-3.0)", self.show_ui_licence)
        menu_action(help_menu, self, "&Third-party notices", self.show_notices)
        help_menu.addSeparator()
        menu_action(help_menu, self, f"&About {APP_NAME}", self.show_about)
        menu_action(help_menu, self, "Check for &updates", self.check_for_updates)
        return help_menu

    @Slot()
    def _show_whether_a_choice_is_remembered(self) -> None:
        """Offer to forget only while there is something to forget."""
        self._forget_close_action.setEnabled(not self.asks_on_close)

    @Slot()
    def choose_folder(self) -> None:
        """Ask for a music folder, remember it and scan it.

        Somebody who has never chosen one is shown how a library wants laying
        out FIRST, so they can go and look at what they have rather than being
        told afterwards. It is offered once: the test is whether a root has
        ever been set, so it needs nothing written down and it never appears
        again to somebody changing folders.
        """
        if not self.library_root:
            self._advise_on_layout()
        chosen = QFileDialog.getExistingDirectory(
            self, "Choose your music folder", self.library_root
        )
        if not chosen:
            return
        self._settings.set_setting(SETTING_ROOT, chosen)
        self.start_scan()

    @Slot()
    def show_equaliser(self) -> None:
        """Open the equalizer, which changes what is heard as it is moved.

        It is given the curve the transport is holding rather than reading a
        setting of its own, so what it opens on is what is actually being
        applied. Every move goes straight back out through the window, which
        applies it and writes it down.
        """
        dialog = EqualiserDialog(
            self, self._transport.equalisation, self.set_equalisation
        )
        dialog.exec()

    def take_issues(self, issues: tuple[LibraryIssue, ...]) -> None:
        """Hold what the library reported and answer the controls that act on it.

        One place rather than two: a load and a scan both arrive here, so the
        button on the strip and the one in the health dialog cannot come to
        disagree about whether there is anything to accept.
        """
        self._issues = issues
        self._bottom_tray.offer_repairs(self.can_repair)

    @property
    def can_repair(self) -> bool:
        """Whether the repair control has anything at all to act on.

        Something outstanding to accept, else something already accepted that
        could be taken back. With neither, the screen would open saying nothing,
        which is what a disabled control is for.
        """
        if self._repairs is None:
            return False
        return bool(self._repairs.acceptable(self._issues) or self._repairs.accepted())

    def _advise_on_layout(self) -> None:
        """Say how a library wants laying out; open the guide where asked."""
        note = LayoutAdviceDialog(self)
        note.exec()
        if note.wants_guide:
            self.show_guide()

    def show_guide(self) -> None:
        """Open the guide to the window."""
        GuideDialog(self).exec()

    def show_health(self) -> None:
        """Open the library health report."""
        HealthDialog(
            self._issues,
            self,
            repair_library=self.repair_library,
            can_repair=self.can_repair,
        ).exec()

    @Slot()
    def repair_library(self) -> None:
        """Accept the corrections the health report describes.

        The dialog reloads the library itself after each acceptance, through
        the same load launch uses, so the window behind it and the screen in
        front both say what is now true rather than what was true when it
        opened. A window built without the service offers nothing, which is
        what keeps every test that is about something else out of this.
        """
        if self._repairs is None:
            return
        RepairDialog(self._repairs, self.load_remembered, self).exec()

    @Slot()
    def show_model_licence(self) -> None:
        """Open the GPL-3.0 text."""
        LicenceDialog(
            "Model licence (GPL-3.0)", resources.model_licence_path(), self
        ).exec()

    @Slot()
    def show_ui_licence(self) -> None:
        """Open the LGPL-3.0 text."""
        LicenceDialog("UI licence (LGPL-3.0)", resources.ui_licence_path(), self).exec()

    @Slot()
    def show_notices(self) -> None:
        """Open what the bundled libraries ask to have said."""
        LicenceDialog(
            "Third-party notices", resources.third_party_notices_path(), self
        ).exec()

    @Slot()
    def show_about(self) -> None:
        """Open the About dialog."""
        AboutDialog(self).exec()

    @Slot()
    def check_for_updates(self) -> None:
        """Ask GitHub whether a newer Stellody has been published.

        Asked from here, every outcome is reported: the offer, that this is
        the newest one, that nobody could be reached. A check the clock
        starts speaks only to offer something; this one was asked for.

        Nothing happens at all when the window was built without a check,
        which is how the tests that care about other things build it.
        """
        if self._updates is not None:
            self._updates.check_now()

    @Slot()
    def open_donation(self) -> None:
        """Hand the donation page to whatever the desktop opens links with.

        Stellody opens no connection of its own here. The address goes outward
        and the browser does the asking, which is why the local-first
        guarantee is unchanged by this button existing.

        A desktop that declines to open it says so in the status bar. Silence
        would leave the user pressing a button that appears to do nothing.
        """
        if not open_externally(DONATE_URL):
            self.statusBar().showMessage(
                "Could not open a browser for the donation page",
                STATUS_TIMEOUT_MS,
            )


def menu_action(menu: QMenu, window: QMainWindow, label: str, slot, checkable=False):
    """Add one action to a menu and return it."""
    action = QAction(label, window)
    action.setCheckable(checkable)
    action.triggered.connect(slot)
    menu.addAction(action)
    return action
