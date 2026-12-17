"""What a discovery run takes in beyond each album artist's own albums. FR-D85.

Pure: no I/O, no framework, no clock.

**Three choices, not one.** Ruled by Oliver on 2026-10-02. One box used to
widen a run to compilations, which meant two things at once: asking about the
artists credited on them while finding the other volumes of their series. Each
costs something different and is wanted for different reasons; DJ mixes
(FR-D80) joined them as a third, so they can be left out as well as offered.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from stellody.domain.album_length import ANY_LENGTH, DEFAULT_FEWEST_TRACKS

if TYPE_CHECKING:
    # Named only: `discovery` imports this module for its run's choices.
    from stellody.domain.discovery import ReleaseGroup


@dataclass(frozen=True, slots=True)
class Including:
    """The choices a run is asked to make, as one value.

    The fewest tracks and the EPs joined the three boxes on 2026-12-17
    (FR-D100, FR-D101): they travel everywhere the choice on DJ mixes does
    and for the same reason, since all say which records are worth offering.
    """

    # The artists credited on compilations inside the ticks. FR-D05, FR-D51.
    credits: bool = False
    # The other volumes of the compilations held. FR-D69, FR-D82.
    series: bool = False
    # DJ mixes in an artist's own list. FR-D80. Offered unless left out, since
    # offering them is what FR-D80 asked for.
    mixes: bool = True
    # The fewest tracks an album offered may hold. FR-D100.
    fewest_tracks: int = DEFAULT_FEWEST_TRACKS
    # Albums whose length the catalogue does not state, kept rather than
    # dropped. Left out unless asked for, as Oliver ruled. FR-D100.
    unstated: bool = False
    # EPs, whatever their length. Left out unless asked for, as Oliver ruled
    # on 2026-12-17. FR-D101.
    eps: bool = False

    def __post_init__(self) -> None:
        if self.fewest_tracks < ANY_LENGTH:
            raise ValueError("a minimum length cannot be below no minimum")

    def admits(self, album: ReleaseGroup) -> bool:
        """Whether this album is long enough and of a type asked for.

        FR-D100, FR-D101.
        """
        return (self.eps or not album.ep) and album.long_enough(
            self.fewest_tracks, self.unstated
        )


# A run that widens to nothing: neither credits nor series, mixes as FR-D80.
OWN_ALBUMS = Including()
# A run that takes in everything there is to take in: what the one box used
# to mean when ticked, plus mixes.
WIDEST = Including(credits=True, series=True)
