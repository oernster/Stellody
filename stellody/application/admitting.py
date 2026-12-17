"""A catalogue answering only with the albums a run admits. FR-D100, FR-D101.

Admitted means long enough for the run's minimum and of a type it asked for:
an EP only while EPs are included.

**Applied once, in front of every stage that offers.** The stages that offer
what an artist released ask `albums_of`: the source artists, the candidates
checked against the years and a candidate expanded later. Standing here, the
rule reaches all three alike; written into each, it would be three rules the
day one of them is changed.

**Never in front of the series stage.** That stage reads a discography to tell
what a held album IS (FR-D82) and whether a name is a placeholder releasing no
album at all; a short album or an EP is still a release there. Filtered, every
artist whose records were all left out would read as a placeholder.

**Standing in front of the memory, never behind it.** What is remembered is
the whole discography, so a run asking differently tomorrow is answered from
memory rather than asking the service again.
"""

from __future__ import annotations

from dataclasses import dataclass

from stellody.application.choosing_covers import Wanted, always_wanted
from stellody.application.discovery_ports import CatalogueSource
from stellody.domain.credit_evidence import Evidence
from stellody.domain.discovery import ReleaseGroup
from stellody.domain.including import Including


@dataclass(frozen=True, slots=True)
class Admitting:
    """A catalogue whose albums answer holds only what the run admits."""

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
        """What this artist released that the run admits, in order."""
        return tuple(
            group
            for group in self.catalogue.albums_of(identifier, wanted)
            if self.including.admits(group)
        )

    def genres_of(
        self, identifier: str, wanted: Wanted = always_wanted
    ) -> tuple[str, ...]:
        """What this artist plays, asked straight through."""
        return self.catalogue.genres_of(identifier, wanted)
