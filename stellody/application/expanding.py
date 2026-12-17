"""What a candidate artist has to offer, asked at the moment somebody asks.

A discovery run names candidate artists without saying what they released. It
could ask; it deliberately does not. A candidate is one the library holds
nothing by, so their whole discography would come back, while asking during the
run costs a paced request for every candidate that survives the genre filter.
Measured on 2026-09-07 against the gap the terms require, that roughly doubles
the second stage, which is already the longer half of a run. Most of those
answers are never looked at. So the cost is paid one artist at a time, by
whoever opens one. FR-D31.

**More patience than a run, through the same retry.** MusicBrainz refused 6 of
10 asks about the same release when measured on 2026-08-31, so a single ask
that gave up on the first refusal would fail more often than it answered. A run
presses each of hundreds of artists twice; this presses one artist five times,
because the cost of waiting falls on somebody who opened that row and is
watching it rather than on a run of 327 with the rest still to do. Reported by
Oliver on 2026-09-08 against The Rolling Stones, whose request is the most
expensive his library asks and so the first a busy service sheds.

Nothing here opens a connection. It says what to ask and what to keep;
`fetching.py` is the module that holds the socket.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from stellody.application.admitting import Admitting
from stellody.application.asking import (
    PATIENCE_FOR_ONE_ARTIST,
    Pause,
    asked,
)
from stellody.application.discovery_ports import CatalogueSource
from stellody.application.ports import CancelledCheck
from stellody.application.remembering import (
    CatalogueMemory,
    Clock,
    NothingKept,
    RememberingCatalogue,
)
from stellody.domain.discovery import ReleaseGroup, everything_offered
from stellody.domain.including import OWN_ALBUMS, Including
from stellody.domain.release_years import ANY_YEAR, ReleaseYears


def never_stopped() -> bool:
    """A caller with nothing to stop, which is the ordinary case here.

    One expansion is one request rather than a run of hundreds, so most callers
    have nothing to cancel. It is still offered, since a window closing while
    an answer is in flight is a stop like any other.
    """
    return False


@dataclass(frozen=True, slots=True)
class Expansion:
    """One question, asked about one candidate artist."""

    catalogue: CatalogueSource
    pause: Pause
    recall: CatalogueMemory = field(default_factory=NothingKept)
    now: Clock = time.time

    def releases_of(
        self,
        identifier: str,
        cancelled: CancelledCheck = never_stopped,
        years: ReleaseYears = ANY_YEAR,
        including: Including = OWN_ALBUMS,
    ) -> tuple[ReleaseGroup, ...]:
        """Everything worth showing by an artist the library holds nothing by.

        The offering rule, the run's years, its choice on DJ mixes, its
        fewest tracks and its choice on EPs are applied here and nothing else
        is: there is no held set to compare against, while the ticked genres
        already chose this artist rather than choosing which of their records
        may be seen. FR-D65, FR-D85, FR-D100, FR-D101.

        A refusal after every attempt, a source that cannot be reached and a
        stop all arrive as the exceptions the ports declare. They are not
        caught here, because what to say about one is a decision for whoever
        asked rather than for this. FR-D32.
        """
        kept = self.recall.remembered()
        # The memory is its own keeper, as it is for a run: each answer is
        # written down the moment it arrives, since the whole file is written
        # only as the application quits and a crash would lose it. FR-D48.
        try:
            return everything_offered(
                asked(
                    Admitting(
                        RememberingCatalogue(
                            self.catalogue, kept, self.now, self.recall
                        ),
                        including,
                    ).albums_of,
                    cancelled,
                    self.pause,
                    identifier,
                    patience=PATIENCE_FOR_ONE_ARTIST,
                ),
                years,
                including.mixes,
            )
        finally:
            self.recall.remember(kept)
