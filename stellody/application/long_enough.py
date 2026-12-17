"""A catalogue answering only with albums long enough for the run. FR-D100.

**Applied once, in front of every stage that offers.** The stages that offer
what an artist released ask `albums_of`: the source artists, the candidates
checked against the years and a candidate expanded later. Standing here, the
minimum reaches all three by the same rule; written into each, it would be
three rules the day one of them is changed.

**Never in front of the series stage.** That stage reads a discography to tell
what a held album IS (FR-D82) and whether a name is a placeholder releasing no
album at all; a short album is still an album there. Filtered, every artist
whose albums are all short would read as a placeholder.

**Standing in front of the memory, never behind it.** What is remembered is
the whole discography, so a run asking for a different minimum tomorrow is
answered from memory rather than asking the service again.
"""

from __future__ import annotations

from dataclasses import dataclass

from stellody.application.choosing_covers import Wanted, always_wanted
from stellody.application.discovery_ports import CatalogueSource
from stellody.domain.credit_evidence import Evidence
from stellody.domain.discovery import ReleaseGroup
from stellody.domain.including import Including


@dataclass(frozen=True, slots=True)
class LongEnough:
    """A catalogue whose albums answer leaves out those below the minimum."""

    catalogue: CatalogueSource
    including: Including

    def identify(self, name: str, wanted: Wanted = always_wanted) -> tuple[str, ...]:
        """Who this name means, asked straight through."""
        return self.catalogue.identify(name, wanted)

    def credited(
        self, evidence: Evidence, wanted: Wanted = always_wanted
    ) -> tuple[str, ...]:
        """Who is credited on a held title, asked straight through."""
        return self.catalogue.credited(evidence, wanted)

    def albums_of(
        self, identifier: str, wanted: Wanted = always_wanted
    ) -> tuple[ReleaseGroup, ...]:
        """What this artist released that reaches the minimum, in order."""
        return tuple(
            group
            for group in self.catalogue.albums_of(identifier, wanted)
            if self.including.long_enough(group)
        )

    def genres_of(
        self, identifier: str, wanted: Wanted = always_wanted
    ) -> tuple[str, ...]:
        """What this artist plays, asked straight through."""
        return self.catalogue.genres_of(identifier, wanted)
