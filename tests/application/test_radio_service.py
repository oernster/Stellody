"""Radio mode's services in one hand: each call reaches the right collaborator."""

from __future__ import annotations

import pathlib

from stellody.application.radio_service import RadioService
from stellody.domain.radio import Station, StationQuery

STATION = Station(uuid="", name="A station", url="http://station.example/live")
LOGO = pathlib.Path("logo.png")


class AskedDirectory:
    """A directory that answers one station and keeps what it was asked."""

    def __init__(self) -> None:
        self.asked: list[StationQuery] = []

    def search(self, query: StationQuery) -> tuple[Station, ...]:
        self.asked.append(query)
        return (STATION,)


class HeldLogos:
    """Logos that hold one file for every station."""

    def logo(self, station: Station) -> pathlib.Path | None:
        return LOGO


def test_stations_are_the_directorys_answer() -> None:
    directory = AskedDirectory()
    service = RadioService(player=None, directory=directory, logos=HeldLogos())
    query = StationQuery(countrycode="GB")
    assert service.stations(query) == (STATION,)
    assert directory.asked == [query]


def test_a_logo_is_the_caches_answer() -> None:
    service = RadioService(player=None, directory=AskedDirectory(), logos=HeldLogos())
    assert service.logo(STATION) == LOGO
