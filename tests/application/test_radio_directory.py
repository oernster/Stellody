"""Asking the radio directory: mirrors, failover, memory (RADIO.md section 11).

Every port is a hand-written fake: the transport answers from a table and
records each question, the record answers what it was given, the clock is a
number the test moves and the shuffle reverses, so its effect can be seen.
"""

from __future__ import annotations

import pytest

from stellody.application.radio_directory import RadioDirectory
from stellody.application.radio_ports import (
    DirectoryRequestError,
    DirectoryUnreachableError,
    MalformedStationError,
)
from stellody.domain.radio import (
    ALL_MIRRORS_HOST,
    FACET_KEEP_S,
    FALLBACK_MIRRORS,
    MIRROR_FAMILY,
    MIRROR_LIST_KEEP_S,
    MIRROR_SERVICE,
    SEARCH_KEEP_S,
    SEARCH_PATH,
    SERVERS_PATH,
    DirectoryAnswer,
    Facet,
    FacetKind,
    StationQuery,
    facet_parameters,
    facet_path,
)

DE1 = f"de1.{MIRROR_FAMILY}"
NL1 = f"nl1.{MIRROR_FAMILY}"
FI1 = f"fi1.{MIRROR_FAMILY}"
UUID = "96062a7b-0601-11e8-ae97-52543be04c81"
STATION = {"stationuuid": UUID, "name": "Jazz", "url": "https://example.com/s"}
FAILS = DirectoryRequestError("refused")


class FakeTransport:
    """Answers each (host, path) from a table; an exception there is raised."""

    def __init__(self, answers: dict[tuple[str, str], object] | None = None) -> None:
        self.answers = answers or {}
        self.asked: list[tuple[str, str, tuple]] = []

    def get_json(self, host: str, path: str, parameters=()) -> object:
        self.asked.append((host, path, parameters))
        answer = self.answers.get((host, path), FAILS)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def hosts_asked(self, path: str) -> list[str]:
        """Which hosts were asked this path, in order."""
        return [host for host, asked, _parameters in self.asked if asked == path]


class FakeRecords:
    """A DNS record naming whatever it was given."""

    def __init__(self, *targets: str) -> None:
        self.targets_named = targets
        self.asked: list[str] = []

    def targets(self, service: str) -> tuple[str, ...]:
        self.asked.append(service)
        return self.targets_named


class FakeClock:
    """A clock that moves only when told to."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def reversed_order(hosts: tuple[str, ...]) -> tuple[str, ...]:
    """A shuffle whose effect a test can see."""
    return tuple(reversed(hosts))


def unshuffled(hosts: tuple[str, ...]) -> tuple[str, ...]:
    """A shuffle that leaves the order as found."""
    return hosts


def directory(transport, records=None, clock=None, shuffle=unshuffled):
    """A directory over fakes, the record naming nothing unless told."""
    return RadioDirectory(
        transport=transport,
        records=records or FakeRecords(),
        clock=clock or FakeClock(),
        shuffle=shuffle,
    )


class TestFindingMirrors:
    """FR-R1 to FR-R4 and FR-R7."""

    def test_the_service_record_names_the_mirrors(self) -> None:
        records = FakeRecords(DE1, "example.com", NL1)
        found = directory(FakeTransport(), records).mirrors()
        assert found == (DE1, NL1)
        assert records.asked == [MIRROR_SERVICE]

    def test_a_silent_record_falls_back_to_the_server_list(self) -> None:
        transport = FakeTransport(
            {(ALL_MIRRORS_HOST, SERVERS_PATH): [{"name": FI1}, {"name": "x.org"}]}
        )
        assert directory(transport).mirrors() == (FI1,)

    def test_a_record_naming_only_strangers_falls_back_too(self) -> None:
        transport = FakeTransport({(ALL_MIRRORS_HOST, SERVERS_PATH): [{"name": FI1}]})
        assert directory(transport, FakeRecords("evil.example")).mirrors() == (FI1,)

    def test_both_failing_falls_back_to_the_built_in_mirrors(self) -> None:
        assert directory(FakeTransport()).mirrors() == FALLBACK_MIRRORS

    def test_a_server_list_naming_nothing_falls_back_too(self) -> None:
        transport = FakeTransport({(ALL_MIRRORS_HOST, SERVERS_PATH): {"no": "list"}})
        assert directory(transport).mirrors() == FALLBACK_MIRRORS

    def test_the_mirrors_are_tried_in_the_shuffled_order(self) -> None:
        transport = FakeTransport()
        ask = directory(transport, FakeRecords(DE1, NL1), shuffle=reversed_order)
        with pytest.raises(DirectoryUnreachableError):
            ask.search(StationQuery())
        assert transport.hosts_asked(SEARCH_PATH) == [NL1, DE1]

    def test_the_list_is_kept_within_a_day(self) -> None:
        records, clock = FakeRecords(DE1), FakeClock()
        ask = directory(FakeTransport(), records, clock)
        ask.mirrors()
        clock.now = MIRROR_LIST_KEEP_S - 1
        ask.mirrors()
        assert len(records.asked) == 1

    def test_the_list_is_found_again_after_a_day(self) -> None:
        records, clock = FakeRecords(DE1), FakeClock()
        ask = directory(FakeTransport(), records, clock)
        ask.mirrors()
        clock.now = MIRROR_LIST_KEEP_S
        ask.mirrors()
        assert len(records.asked) == 2


class TestFailingOver:
    """FR-R5 and FR-R6."""

    def test_a_failing_mirror_hands_the_question_on(self) -> None:
        transport = FakeTransport({(NL1, SEARCH_PATH): [STATION]})
        found = directory(transport, FakeRecords(DE1, NL1)).search(StationQuery())
        assert [station.name for station in found] == ["Jazz"]
        assert transport.hosts_asked(SEARCH_PATH) == [DE1, NL1]

    def test_the_mirror_that_answered_is_asked_first_after(self) -> None:
        transport = FakeTransport({(NL1, SEARCH_PATH): [STATION]})
        ask = directory(transport, FakeRecords(DE1, NL1))
        ask.search(StationQuery(name="a"))
        ask.search(StationQuery(name="b"))
        assert transport.hosts_asked(SEARCH_PATH) == [DE1, NL1, NL1]
        assert ask.mirrors() == (NL1, DE1)

    def test_every_mirror_failing_is_unreachable(self) -> None:
        with pytest.raises(DirectoryUnreachableError):
            directory(FakeTransport(), FakeRecords(DE1, NL1)).search(StationQuery())

    def test_every_mirror_failing_sends_the_next_ask_to_find_them_again(self) -> None:
        records = FakeRecords(DE1)
        ask = directory(FakeTransport(), records)
        for _attempt in range(2):
            with pytest.raises(DirectoryUnreachableError):
                ask.search(StationQuery())
        assert len(records.asked) == 2


class TestSearching:
    """FR-R9 and FR-R11."""

    def test_the_query_is_sent_as_its_parameters(self) -> None:
        transport = FakeTransport({(DE1, SEARCH_PATH): []})
        query = StationQuery(name="jazz", countrycode="GB")
        directory(transport, FakeRecords(DE1)).search(query)
        assert transport.asked == [(DE1, SEARCH_PATH, query.parameters())]

    def test_a_repeated_search_is_answered_from_memory(self) -> None:
        transport, clock = FakeTransport({(DE1, SEARCH_PATH): [STATION]}), FakeClock()
        ask = directory(transport, FakeRecords(DE1), clock)
        first = ask.search(StationQuery())
        clock.now = SEARCH_KEEP_S - 1
        assert ask.search(StationQuery()) == first
        assert len(transport.hosts_asked(SEARCH_PATH)) == 1

    def test_a_search_is_asked_again_once_its_time_is_up(self) -> None:
        transport, clock = FakeTransport({(DE1, SEARCH_PATH): [STATION]}), FakeClock()
        ask = directory(transport, FakeRecords(DE1), clock)
        ask.search(StationQuery())
        clock.now = SEARCH_KEEP_S
        ask.search(StationQuery())
        assert len(transport.hosts_asked(SEARCH_PATH)) == 2

    def test_a_different_page_is_a_different_search(self) -> None:
        transport = FakeTransport({(DE1, SEARCH_PATH): []})
        ask = directory(transport, FakeRecords(DE1))
        ask.search(StationQuery())
        ask.search(StationQuery().next_page())
        assert len(transport.hosts_asked(SEARCH_PATH)) == 2


class TestFacets:
    """FR-R12."""

    def test_a_facet_list_is_asked_once_a_day(self) -> None:
        path = facet_path(FacetKind.CODECS)
        transport = FakeTransport({(DE1, path): [{"name": "MP3", "stationcount": 3}]})
        clock = FakeClock()
        ask = directory(transport, FakeRecords(DE1), clock)
        assert ask.facets(FacetKind.CODECS) == (Facet(name="MP3", stations=3),)
        assert transport.asked[-1][2] == facet_parameters()
        clock.now = FACET_KEEP_S - 1
        ask.facets(FacetKind.CODECS)
        assert len(transport.hosts_asked(path)) == 1
        clock.now = FACET_KEEP_S
        ask.facets(FacetKind.CODECS)
        assert len(transport.hosts_asked(path)) == 2


class TestCountingAndVoting:
    """FR-R13 to FR-R15."""

    def test_a_counted_play_asks_once_and_reports_acceptance(self) -> None:
        path = f"/json/url/{UUID}"
        transport = FakeTransport({(DE1, path): {"ok": True, "message": "ok"}})
        assert directory(transport, FakeRecords(DE1)).count_play(UUID) is True
        assert transport.hosts_asked(path) == [DE1]

    def test_a_count_nobody_heard_is_reported_not_raised(self) -> None:
        assert directory(FakeTransport(), FakeRecords(DE1)).count_play(UUID) is False

    def test_a_count_the_directory_refused_is_reported(self) -> None:
        path = f"/json/url/{UUID}"
        transport = FakeTransport({(DE1, path): {"ok": False}})
        assert directory(transport, FakeRecords(DE1)).count_play(UUID) is False

    def test_a_vote_carries_the_directory_s_own_words(self) -> None:
        path = f"/json/vote/{UUID}"
        said = {"ok": False, "message": "you are voting for the same station too often"}
        transport = FakeTransport({(DE1, path): said})
        answer = directory(transport, FakeRecords(DE1)).vote(UUID.upper())
        assert answer == DirectoryAnswer(accepted=False, message=said["message"])
        assert transport.hosts_asked(path) == [DE1]

    def test_a_vote_nobody_heard_is_unreachable(self) -> None:
        with pytest.raises(DirectoryUnreachableError):
            directory(FakeTransport(), FakeRecords(DE1)).vote(UUID)

    @pytest.mark.parametrize("call", ["count_play", "vote"])
    def test_a_malformed_identity_is_refused_unasked(self, call: str) -> None:
        transport = FakeTransport()
        ask = directory(transport, FakeRecords(DE1))
        with pytest.raises(MalformedStationError):
            getattr(ask, call)("../../json/servers")
        assert transport.asked == []
