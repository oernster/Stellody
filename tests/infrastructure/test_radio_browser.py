"""The radio directory's transport against a real loopback service (RADIO.md 11).

The service is `fetching_support.Service`, bound to 127.0.0.1, so nothing
leaves the machine. The transport is handed a reach admitting that address
over plain http; the reach it ships with admits only the directory's mirrors
over https, which `TestWhereItMayGo` holds.
"""

from __future__ import annotations

import pytest
from fetching_support import LOOPBACK, Service

from stellody.application.radio_ports import DirectoryRequestError
from stellody.domain.radio import SEARCH_PATH, StationQuery
from stellody.infrastructure.courtesy import USER_AGENT
from stellody.infrastructure.radio_browser import RadioBrowserTransport
from stellody.infrastructure.reach import Reach

LOOPBACK_REACH = Reach(hosts=frozenset({LOOPBACK}), scheme="http")
SERVER_ERROR = 500
# Short enough that a test about a silence ends quickly.
QUICK_TIMEOUT_S = 0.3
SMALL_CAP_BYTES = 16


def _netloc(service: Service, host: str = LOOPBACK) -> str:
    """Host and port, as the directory hands a mirror's name to the transport."""
    return service.address_as(host).split("//", 1)[1].split("/", 1)[0]


@pytest.fixture
def served():
    """A loopback service configured by the test's parameters, then closed."""
    made: list[Service] = []

    def make(**options) -> Service:
        service = Service(**options)
        made.append(service)
        return service

    yield make
    for service in made:
        service.close()


def transport(**options) -> RadioBrowserTransport:
    """The transport held to the loopback address."""
    return RadioBrowserTransport(reach=LOOPBACK_REACH, **options)


def test_every_request_names_stellody(served) -> None:
    """FR-R8: the one user agent and an Accept header naming JSON."""
    service = served(body=[])
    transport().get_json(_netloc(service), SEARCH_PATH, StationQuery().parameters())
    assert service.agents == [USER_AGENT]
    assert service.headers[0]["Accept"] == "application/json"


def test_the_question_is_asked_at_its_path_with_its_parameters(served) -> None:
    service = served(body={"ok": True})
    parameters = (("name", "drum & bass"), ("tagList", "uk garage,jazz"))
    answer = transport().get_json(_netloc(service), SEARCH_PATH, parameters)
    assert answer == {"ok": True}
    assert service.asked == [
        f"{SEARCH_PATH}?name=drum+%26+bass&tagList=uk+garage%2Cjazz"
    ]


def test_a_question_with_no_parameters_carries_no_query(served) -> None:
    service = served(body=[])
    transport().get_json(_netloc(service), "/json/codecs")
    assert service.asked == ["/json/codecs"]


@pytest.mark.parametrize(
    "options",
    [{"status": SERVER_ERROR, "body": []}, {"text": "<html>busy</html>"}],
)
def test_a_failure_or_a_garbled_answer_is_one_error(served, options) -> None:
    service = served(**options)
    with pytest.raises(DirectoryRequestError):
        transport().get_json(_netloc(service), SEARCH_PATH)


def test_a_silence_is_given_up_on(served) -> None:
    service = served(hangs=True)
    with pytest.raises(DirectoryRequestError):
        transport(timeout_s=QUICK_TIMEOUT_S).get_json(_netloc(service), SEARCH_PATH)


def test_an_answer_past_the_cap_is_refused(served) -> None:
    service = served(text="x" * (SMALL_CAP_BYTES + 1))
    with pytest.raises(DirectoryRequestError, match="larger"):
        transport(answer_cap_bytes=SMALL_CAP_BYTES).get_json(
            _netloc(service), SEARCH_PATH
        )


class TestWhereItMayGo:
    """FR-R16: the directory's mirrors over https and nowhere else."""

    def test_the_shipped_reach_refuses_plain_http_unasked(self, served) -> None:
        service = served(body=[])
        with pytest.raises(DirectoryRequestError, match="not a directory address"):
            RadioBrowserTransport().get_json(_netloc(service), SEARCH_PATH)
        assert service.asked == []

    def test_the_shipped_reach_admits_only_the_mirror_family(self) -> None:
        shipped = RadioBrowserTransport()
        assert shipped.address("de1.api.radio-browser.info", "/json/codecs") == (
            "https://de1.api.radio-browser.info/json/codecs"
        )
        with pytest.raises(DirectoryRequestError):
            shipped.get_json("example.com", "/json/codecs")

    def test_a_host_outside_the_reach_is_refused_unasked(self, served) -> None:
        service = served(body=[])
        with pytest.raises(DirectoryRequestError):
            transport().get_json(_netloc(service, "localhost"), SEARCH_PATH)
        assert service.asked == []

    def test_a_redirect_leaving_the_reach_is_refused(self, served) -> None:
        elsewhere = served(body=["followed"])
        service = served(redirect_to=elsewhere.address_as("localhost"))
        with pytest.raises(DirectoryRequestError):
            transport().get_json(_netloc(service), SEARCH_PATH)
        assert elsewhere.asked == []

    def test_a_path_cannot_add_a_query(self) -> None:
        address = transport().address("127.0.0.1", "/json/url/a?b=c")
        assert address == "http://127.0.0.1/json/url/a%3Fb%3Dc"
