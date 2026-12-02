"""The window's half of Radio mode's Filter (RADIO.md section 17).

Filter means the library's filter in Player mode and this one in Radio mode:
one button, one menu entry, each asking the mode in force (FR-R68). Each mode
keeps its own filter, so the library's is shown again, unchanged, on the way
back.

**The lists are fetched before the dialog opens** (FR-R66). They wait on the
directory, so they are asked off the interface thread; the directory keeps
each for a day, so a second opening is answered at once. A list out of reach
is said along the foot and no dialog opens (FR-R70).

**The dialog does not block.** It is opened window modal and answers through
its accepted signal, so nothing waits on it.
"""

from __future__ import annotations

from PySide6.QtWidgets import QDialog

from stellody.domain.radio import FacetKind
from stellody.domain.radio_filter import StationFilter
from stellody.ui.errand_worker import ErrandRunner
from stellody.ui.radio_words import LISTS_UNREACHABLE
from stellody.ui.settings_keys import UNPLAYABLE_MESSAGE_MS
from stellody.ui.station_filter_dialog import Choices, StationFilterDialog
from stellody.ui.tray_metrics import STATION_FILTER_TOOLTIP

LIBRARY_FILTER_ENTRY = "&Filter the library..."
STATION_FILTER_ENTRY = "&Filter stations..."


class RadioFiltering:
    """Narrowing a country's stations by language, genre, codec and bitrate."""

    def start_radio_filtering(self) -> None:
        """Begin with nothing asked; build the errand the lists come by."""
        self._station_filter = StationFilter()
        self._fetching_choices = ErrandRunner(self)
        self._station_filter_dialog: QDialog | None = None

    def open_station_filter(self) -> None:
        """Fetch what can be chosen, then ask.

        One fetch at a time: the runner refuses a second while one runs.
        """
        if self._radio is None:
            return
        radio = self._radio

        def fetch() -> Choices:
            return Choices(
                languages=radio.facets(FacetKind.LANGUAGES),
                genres=radio.facets(FacetKind.TAGS),
                codecs=radio.facets(FacetKind.CODECS),
            )

        self._fetching_choices.start(
            fetch, self._choices_held, self._choices_out_of_reach
        )

    def _choices_held(self, choices: Choices) -> None:
        """Open the dialog on the filter in force."""
        dialog = StationFilterDialog(self._station_filter, choices, self)
        dialog.accepted.connect(lambda: self.use_station_filter(dialog.chosen()))
        self._station_filter_dialog = dialog
        dialog.open()

    def _choices_out_of_reach(self, error: Exception) -> None:
        """Say why nothing can be chosen; open nothing (FR-R70)."""
        self.statusBar().showMessage(
            LISTS_UNREACHABLE.format(reason=error), UNPLAYABLE_MESSAGE_MS
        )

    def use_station_filter(self, chosen: StationFilter) -> None:
        """Put the filter in force; ask for the country shown again (FR-R67)."""
        self._station_filter = chosen
        self.show_station_filtering()
        if self._country is not None:
            self.show_country(self._country)

    def show_station_filtering(self) -> None:
        """Hold the button down while a filter is on, naming it (FR-R68)."""
        asked = self._station_filter
        self._tray.set_filtering(
            not asked.is_open, asked.worded(), STATION_FILTER_TOOLTIP
        )

    def show_filter_for_mode(self, radio: bool) -> None:
        """Show the filter of the mode in force, on the button and the menu."""
        if radio:
            self.show_station_filtering()
        else:
            self.show_filtering()
        self._filter_action.setText(
            STATION_FILTER_ENTRY if radio else LIBRARY_FILTER_ENTRY
        )
