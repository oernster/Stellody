"""Radio mode's services in one hand: the player, the directory, the logos.

The window is handed this rather than three collaborators, so Radio mode
reaches the network only through what is here (RADIO.md section 15). Every
call but the player's `status` and `stop` waits on the network, so each is
asked off the interface thread.
"""

from __future__ import annotations

import pathlib
from dataclasses import dataclass

from stellody.application.radio_directory import RadioDirectory
from stellody.application.radio_playing import RadioPlayer
from stellody.application.radio_ports import StationLogos
from stellody.domain.radio import Station, StationQuery


@dataclass(frozen=True, slots=True)
class RadioService:
    """What Radio mode asks of the world beyond the window."""

    player: RadioPlayer
    directory: RadioDirectory
    logos: StationLogos

    def stations(self, query: StationQuery) -> tuple[Station, ...]:
        """One page of stations; raises DirectoryUnreachableError."""
        return self.directory.search(query)

    def logo(self, station: Station) -> pathlib.Path | None:
        """The station's logo file; None where there is none to show."""
        return self.logos.logo(station)
