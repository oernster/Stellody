"""Radio mode's services in one hand: each call reaches the right collaborator."""

from __future__ import annotations

import pathlib

from stellody.application.radio_service import RadioService
from stellody.domain.radio import Facet, FacetKind, Station, StationQuery

STATION = Station(uuid="", name="A station", url="http://station.example/live")
LOGO = pathlib.Path("logo.png")


class AskedDirectory:
    """A directory that answers one station and keeps what it was asked."""

    def __init__(self) -> None:
        self.asked: list[StationQuery] = []

    def search(self, query: StationQuery) -> tuple[Station, ...]:
        self.asked.append(query)
        return (STATION,)

    def facets(self, kind: FacetKind) -> tuple[Facet, ...]:
        return (Facet(name=kind.value, stations=1),)


class HeldLogos:
    """Logos that hold one file for every station."""

    def logo(self, station: Station) -> pathlib.Path | None:
        return LOGO


def test_stations_are_the_directorys_answer() -> None:
    directory = AskedDirectory()
    service = RadioService(None, directory, HeldLogos(), library=None)
    query = StationQuery(countrycode="GB")
    assert service.stations(query) == (STATION,)
    assert directory.asked == [query]


def test_a_logo_is_the_caches_answer() -> None:
    service = RadioService(None, AskedDirectory(), HeldLogos(), library=None)
    assert service.logo(STATION) == LOGO


def test_a_facet_list_is_the_directorys_answer() -> None:
    service = RadioService(None, AskedDirectory(), HeldLogos(), library=None)
    assert service.facets(FacetKind.TAGS) == (Facet(name="tags", stations=1),)
