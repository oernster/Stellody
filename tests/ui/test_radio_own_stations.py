"""The listener's own stations and M3U, offered in Radio mode (RADIO.md item 44).

Driven against a real window over a stand-in radio holding the real radio
library over a store in memory. The two file pickers are stood in front of,
so no dialog opens; the files themselves are real, in a temporary folder.
"""

from __future__ import annotations

import pathlib

import pytest
from menu_support import entries
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication
from radio_support import StandInRadio, settled, station
from recording_player import RecordingPlayer
from tray_support import RememberingStore, build

from stellody.domain.radio_library import is_custom
from stellody.ui import radio_own_stations
from stellody.ui.radio_own_stations import (
    ADD_STATION,
    EXPORT_FAVOURITES,
    IMPORT_FAVOURITES,
)
from stellody.ui.station_form import NOT_A_STREAM, StationForm

STREAM = "https://example.com/stream"
OWN_LINES = [ADD_STATION, IMPORT_FAVOURITES, EXPORT_FAVOURITES]
FILE_ENTRIES = (
    "Add a station by address...",
    "Import favourites...",
    "Export favourites...",
)
# Far below any line the lists could hold, so a press lands on no station.
NOWHERE = QPoint(1, 10_000)


@pytest.fixture
def made(application: QApplication):
    """A window in Radio mode over a stand-in radio, closed afterwards."""
    radio = StandInRadio()
    window = build(RememberingStore(), RecordingPlayer(), radio=radio)
    window.enter_radio()
    yield window, radio
    settled(window)
    window.close()


def _menu(window, view, point: QPoint) -> list[str]:
    """The words of the station menu raised over `view` at `point`."""
    window._raise_station_menu(view, point)
    menu = window._station_menu
    words = [action.text() for action in menu.actions() if not action.isSeparator()]
    menu.hide()
    return words


class TestTheForm:
    def test_an_address_that_is_not_a_stream_is_refused_in_place(
        self, application: QApplication
    ) -> None:
        form = StationForm()
        form.address.setText("ftp://example.com/stream")
        form.add()
        assert form.problem.text() == NOT_A_STREAM
        assert form.result() == 0, "still open"

    def test_a_stream_address_is_accepted(self, application: QApplication) -> None:
        form = StationForm()
        form.name.setText("My station")
        form.address.setText(f"  {STREAM} ")
        form.add()
        assert form.chosen() == ("My station", STREAM)
        assert form.result() == StationForm.DialogCode.Accepted


class TestWhereItIsOffered:
    def test_the_file_menu_offers_it_in_radio_mode_only(self, made) -> None:
        window, _ = made
        assert all(entries(window)[label] for label in FILE_ENTRIES)
        window.leave_radio()
        assert not set(FILE_ENTRIES) & set(entries(window))

    def test_the_favourites_offer_it_off_a_station(self, made) -> None:
        window, _ = made
        assert _menu(window, window._sidebar.favourites, NOWHERE) == OWN_LINES


class TestKeepingOne:
    def test_a_station_added_by_address_joins_the_favourites(self, made) -> None:
        window, radio = made
        window.keep_own_station("My station", STREAM)
        (kept,) = radio.library.favourites()
        assert is_custom(kept.station.uuid)
        assert kept.name == "My station"
        assert window._sidebar.favourites.lines.stations() == (kept.station,)

    def test_letting_it_go_forgets_it(self, made) -> None:
        window, radio = made
        window.keep_own_station("My station", STREAM)
        uuid = radio.library.favourites()[0].station.uuid
        window._forget(uuid)
        assert radio.library.favourites() == ()
        assert radio.library.customs() == ()


class TestM3u:
    def test_export_writes_the_favourites(
        self, made, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        window, radio = made
        radio.library.add_favourite(station(1))
        target = tmp_path / "out.m3u"
        monkeypatch.setattr(radio_own_stations, "save_path", lambda _p: str(target))
        window.export_favourites()
        written = target.read_text(encoding="utf-8")
        assert station(1).url in written
        assert written.startswith("#EXTM3U")
        assert "Exported 1 favourites to out.m3u" in window.statusBar().currentMessage()

    def test_a_file_that_cannot_be_written_is_said(
        self, made, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        window, _ = made
        nowhere = tmp_path / "missing folder" / "out.m3u"
        monkeypatch.setattr(radio_own_stations, "save_path", lambda _p: str(nowhere))
        window.export_favourites()
        assert "Could not write out.m3u" in window.statusBar().currentMessage()
        assert not nowhere.parent.exists()

    def test_import_adds_an_unknown_address_as_the_listener_s_own(
        self, made, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        window, radio = made
        source = tmp_path / "in.m3u"
        source.write_text(f"#EXTM3U\n#EXTINF:-1,Elsewhere\n{STREAM}\n", "utf-8")
        monkeypatch.setattr(radio_own_stations, "open_path", lambda _p: str(source))
        window.import_favourites()
        (kept,) = radio.library.favourites()
        assert is_custom(kept.station.uuid)
        assert kept.name == "Elsewhere"
        assert window._sidebar.favourites.lines.rowCount() == 1

    def test_a_cancelled_picker_does_nothing(
        self, made, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        window, radio = made
        monkeypatch.setattr(radio_own_stations, "open_path", lambda _p: "")
        monkeypatch.setattr(radio_own_stations, "save_path", lambda _p: "")
        window.import_favourites()
        window.export_favourites()
        assert radio.library.favourites() == ()

    def test_a_file_that_cannot_be_read_is_said(
        self, made, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        window, _ = made
        missing = tmp_path / "gone.m3u"
        monkeypatch.setattr(radio_own_stations, "open_path", lambda _p: str(missing))
        window.import_favourites()
        assert "Could not read gone.m3u" in window.statusBar().currentMessage()
