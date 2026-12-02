"""Asking the Radio Browser directory, politely (RADIO.md section 11).

**One mirror at a time.** The directory is run by volunteers across a handful
of mirrors. The list is found once a day (the service record, else the
server list, else the mirrors named in the domain), shuffled so every
installation does not lean on the same one, then asked in order: a mirror
that fails hands the question to the next; the one that answers is asked
first from then on.

**Nothing is asked twice when once will do.** An identical search inside
`SEARCH_KEEP_S` and a facet list inside `FACET_KEEP_S` are answered from
memory. Nothing here runs on a timer: every request is somebody's call.

Time and the shuffle are handed in, so the whole of this is exercised with no
clock, no randomness and no network.
"""

from __future__ import annotations

from collections.abc import Callable

from stellody.application.radio_ports import (
    DirectoryRequestError,
    DirectoryTransport,
    DirectoryUnreachableError,
    MalformedStationError,
    MirrorRecords,
)
from stellody.domain.radio import (
    ALL_MIRRORS_HOST,
    CLICK_PATH,
    FACET_KEEP_S,
    FALLBACK_MIRRORS,
    MIRROR_LIST_KEEP_S,
    MIRROR_SERVICE,
    SEARCH_KEEP_S,
    SEARCH_PATH,
    SERVERS_PATH,
    VOTE_PATH,
    DirectoryAnswer,
    Facet,
    FacetKind,
    Parameters,
    Shuffle,
    Station,
    StationQuery,
    answer_from,
    facet_parameters,
    facet_path,
    facets_from,
    is_station_uuid,
    mirrors_from_servers,
    mirrors_named,
    stations_from,
)

Clock = Callable[[], float]


class RadioDirectory:
    """The directory as Stellody asks it: mirrors, searches, facets, calls."""

    def __init__(
        self,
        transport: DirectoryTransport,
        records: MirrorRecords,
        clock: Clock,
        shuffle: Shuffle,
    ) -> None:
        self._transport = transport
        self._records = records
        self._clock = clock
        self._shuffle = shuffle
        self._mirrors: tuple[str, ...] = ()
        self._found_at: float | None = None
        self._searches: dict[StationQuery, tuple[float, tuple[Station, ...]]] = {}
        self._facets: dict[FacetKind, tuple[float, tuple[Facet, ...]]] = {}

    def mirrors(self) -> tuple[str, ...]:
        """The mirrors in the order they will be asked, found again daily."""
        if self._found_at is None or self._older_than(
            self._found_at, MIRROR_LIST_KEEP_S
        ):
            self._mirrors = self._shuffle(self._find_mirrors())
            self._found_at = self._clock()
        return self._mirrors

    def search(self, query: StationQuery) -> tuple[Station, ...]:
        """One page of stations; raises DirectoryUnreachableError."""
        held = self._searches.get(query)
        if held is not None and not self._older_than(held[0], SEARCH_KEEP_S):
            return held[1]
        stations = stations_from(self._ask(SEARCH_PATH, query.parameters()))
        self._forget_stale_searches()
        self._searches[query] = (self._clock(), stations)
        return stations

    def facets(self, kind: FacetKind) -> tuple[Facet, ...]:
        """One list a search can be narrowed by; raises DirectoryUnreachableError."""
        held = self._facets.get(kind)
        if held is not None and not self._older_than(held[0], FACET_KEEP_S):
            return held[1]
        facets = facets_from(self._ask(facet_path(kind), facet_parameters()))
        self._facets[kind] = (self._clock(), facets)
        return facets

    def count_play(self, uuid: str) -> bool:
        """Tell the directory a station was started; False where nobody heard.

        A count that cannot be delivered is no reason to stop the music, so it
        reports rather than raises.
        """
        path = CLICK_PATH.format(uuid=self._checked(uuid))
        try:
            return answer_from(self._ask(path)).accepted
        except DirectoryUnreachableError:
            return False

    def vote(self, uuid: str) -> DirectoryAnswer:
        """Vote for a station; the directory's own answer, refusals included."""
        return answer_from(self._ask(VOTE_PATH.format(uuid=self._checked(uuid))))

    def _ask(self, path: str, parameters: Parameters = ()) -> object:
        """The first answer any mirror gives, that mirror asked first after."""
        mirrors = self.mirrors()
        for host in mirrors:
            try:
                answer = self._transport.get_json(host, path, parameters)
            except DirectoryRequestError:
                continue
            self._mirrors = (host, *(other for other in mirrors if other != host))
            return answer
        # Every mirror failed, so the list itself may be what is stale.
        self._found_at = None
        raise DirectoryUnreachableError("no mirror of the radio directory answered")

    def _find_mirrors(self) -> tuple[str, ...]:
        """The service record's mirrors, else the server list's, else the domain's."""
        named = mirrors_named(self._records.targets(MIRROR_SERVICE))
        if named:
            return named
        try:
            listed = mirrors_from_servers(
                self._transport.get_json(ALL_MIRRORS_HOST, SERVERS_PATH)
            )
        except DirectoryRequestError:
            listed = ()
        return listed or FALLBACK_MIRRORS

    def _older_than(self, stamp: float, keep_s: float) -> bool:
        """Whether something stamped then has outlived how long it is kept."""
        return self._clock() - stamp >= keep_s

    def _forget_stale_searches(self) -> None:
        """Drop every answer past its time, so memory holds only current ones."""
        self._searches = {
            query: held
            for query, held in self._searches.items()
            if not self._older_than(held[0], SEARCH_KEEP_S)
        }

    @staticmethod
    def _checked(uuid: str) -> str:
        """The identity, refused unless it is one (it goes into an address)."""
        if not is_station_uuid(uuid):
            raise MalformedStationError(f"not a station identity: {uuid!r}")
        return uuid.lower()
