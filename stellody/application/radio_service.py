"""Radio mode's services in one hand: player, directory, logos and library.

The window is handed this rather than four collaborators, so Radio mode
reaches the network only through what is here (RADIO.md section 15). Every
call but the player's `status` and `stop` waits on the network, so each is
asked off the interface thread. The library is the exception the other way:
it reads the window's own database, so it is asked ON that thread (section 16).
"""

from __future__ import annotations

import pathlib
from dataclasses import dataclass

from stellody.application.radio_directory import RadioDirectory
from stellody.application.radio_library import RadioLibrary
from stellody.application.radio_playing import RadioPlayer
from stellody.application.radio_ports import StationLogos
from stellody.domain.radio import Facet, FacetKind, Station, StationQuery


@dataclass(frozen=True, slots=True)
class RadioService:
    """What Radio mode asks of the world beyond the window."""

    player: RadioPlayer
    directory: RadioDirectory
    logos: StationLogos
    library: RadioLibrary

    def stations(self, query: StationQuery) -> tuple[Station, ...]:
        """One page of stations; raises DirectoryUnreachableError."""
        return self.directory.search(query)

    def facets(self, kind: FacetKind) -> tuple[Facet, ...]:
        """One list a search can be narrowed by; raises DirectoryUnreachableError."""
        return self.directory.facets(kind)

    def logo(self, station: Station) -> pathlib.Path | None:
        """The station's logo file; None where there is none to show."""
        return self.logos.logo(station)
