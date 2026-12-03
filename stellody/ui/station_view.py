"""The station playing, filling Radio mode's area (RADIO.md FR-R79, FR-R80).

Its picture is drawn the way the grid draws a station (the logo, else its
initials tile), only larger; its details are one plain-text line each, so a
name carrying markup is shown as written rather than read as it. The homepage
is the one link, offered only when it is an http or https address, since
everything here came from the directory.
"""

from __future__ import annotations

import html
from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from stellody.domain.radio import is_stream_address
from stellody.ui.covering import CoverSize
from stellody.ui.station_words import StationDetails

# As large as the largest art size the grid draws, so the view reads as the
# same picture brought forward.
STATION_VIEW_PX = int(CoverSize.EXTRA_LARGE)
NAME_SCALE = 1.6
LINK = '<a href="{href}">{text}</a>'


def _plain(parent: QWidget) -> QLabel:
    """A centred line that shows its text as written."""
    label = QLabel(parent)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
    label.setWordWrap(True)
    return label


class StationView(QWidget):
    """The picture, the name and the details of the station playing."""

    def __init__(self, parent: QWidget, open_link: Callable[[str], object]) -> None:
        super().__init__(parent)
        self.picture = QLabel(self)
        self.picture.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.name = _plain(self)
        font = self.name.font()
        font.setPointSizeF(font.pointSizeF() * NAME_SCALE)
        font.setBold(True)
        self.name.setFont(font)
        self.homepage = QLabel(self)
        self.homepage.setTextFormat(Qt.TextFormat.RichText)
        self.homepage.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.homepage.linkActivated.connect(open_link)
        self._column = QVBoxLayout(self)
        self._column.addStretch(1)
        self._column.addWidget(self.picture)
        self._column.addWidget(self.name)
        self.details: list[QLabel] = []
        self._column.addWidget(self.homepage)
        self._column.addStretch(1)

    def show_details(self, details: StationDetails, picture: QPixmap) -> None:
        """Draw this station: the first line is its name, the rest beneath."""
        self.picture.setPixmap(picture)
        name, *rest = details.lines or ("",)
        self.name.setText(name)
        while len(self.details) < len(rest):
            line = _plain(self)
            self._column.insertWidget(self._column.indexOf(self.homepage), line)
            self.details.append(line)
        for line, text in zip(self.details, rest + [""] * len(self.details)):
            line.setText(text)
            line.setVisible(bool(text))
        address = details.homepage
        linked = is_stream_address(address)
        self.homepage.setText(
            LINK.format(href=html.escape(address), text=html.escape(address))
            if linked
            else ""
        )
        self.homepage.setVisible(linked)

    def lines_shown(self) -> tuple[str, ...]:
        """Every line on show, the name first: what a reader sees."""
        shown = [self.name.text()]
        shown.extend(line.text() for line in self.details if not line.isHidden())
        return tuple(shown)
