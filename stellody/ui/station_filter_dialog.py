"""Choosing what Radio mode's stations are narrowed by (RADIO.md FR-R66).

Four lists, one choice each: language, genre, codec and the lowest bitrate.
Each opens on the filter in force and starts with Any, which asks nothing. The
languages, genres and codecs are the directory's own, biggest first (item 30);
the bitrates are the steps ruled (item 32).

The foot is the library filter's (`filter_controls.py`): Cancel alone on the
left, Clear and Filter on the right. Filter is offered only where pressing it
changes something, as the library's is.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtWidgets import QComboBox, QFormLayout, QVBoxLayout, QWidget

from stellody.domain.radio import Facet
from stellody.domain.radio_filter import (
    ANY_BITRATE,
    BITRATE_STEPS,
    KBPS,
    StationFilter,
    capitalised,
)
from stellody.ui.dialogs import FirstStopDialog
from stellody.ui.filter_controls import filter_controls

TITLE = "Filter stations"
APPLY_LABEL = "Filter"
ANY = "Any"
LANGUAGE_LABEL = "&Language"
GENRE_LABEL = "&Genre"
CODEC_LABEL = "&Codec"
BITRATE_LABEL = "&At least"


@dataclass(frozen=True, slots=True)
class Choices:
    """What the directory offers to narrow by, biggest first."""

    languages: tuple[Facet, ...] = ()
    genres: tuple[Facet, ...] = ()
    codecs: tuple[Facet, ...] = ()


def _offering(parent: QWidget, names: tuple[str, ...], held: str) -> QComboBox:
    """Any, then each name; the one held chosen, kept even if no longer listed.

    Each name is shown capitalised; its data stays the directory's own spelling,
    since that is what the search sends.
    """
    box = QComboBox(parent)
    box.addItem(ANY, "")
    for name in names:
        box.addItem(capitalised(name), name)
    if held and held not in names:
        box.addItem(capitalised(held), held)
    box.setCurrentIndex(box.findData(held))
    return box


class StationFilterDialog(FirstStopDialog):
    """The four choices, opened on the filter in force."""

    def __init__(
        self, held: StationFilter, choices: Choices, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self._held = held
        self.language = _offering(
            self, tuple(f.name for f in choices.languages), held.language
        )
        self.genre = _offering(self, tuple(f.name for f in choices.genres), held.genre)
        self.codec = _offering(self, tuple(f.name for f in choices.codecs), held.codec)
        self.bitrate = QComboBox(self)
        for kbps in BITRATE_STEPS:
            words = ANY if kbps == ANY_BITRATE else KBPS.format(kbps=kbps)
            self.bitrate.addItem(words, kbps)
        self.bitrate.setCurrentIndex(self.bitrate.findData(held.bitrate_min))
        form = QFormLayout()
        for label, box in (
            (LANGUAGE_LABEL, self.language),
            (GENRE_LABEL, self.genre),
            (CODEC_LABEL, self.codec),
            (BITRATE_LABEL, self.bitrate),
        ):
            form.addRow(label, box)
            box.currentIndexChanged.connect(self._offer_apply)
        self.controls = filter_controls(self, APPLY_LABEL, self.clear)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addLayout(self.controls.row)
        self._offer_apply()

    def boxes(self) -> tuple[QComboBox, ...]:
        """The four choices, top to bottom."""
        return (self.language, self.genre, self.codec, self.bitrate)

    def chosen(self) -> StationFilter:
        """The filter the four choices make."""
        return StationFilter(
            language=self.language.currentData(),
            genre=self.genre.currentData(),
            codec=self.codec.currentData(),
            bitrate_min=self.bitrate.currentData(),
        )

    def clear(self) -> None:
        """Set every choice back to Any."""
        for box in self.boxes():
            box.setCurrentIndex(0)

    def _offer_apply(self, *_changed: int) -> None:
        """Offer Filter only where pressing it would change what is shown."""
        self.controls.apply.setEnabled(self.chosen() != self._held)
