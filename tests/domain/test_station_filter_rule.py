"""What Radio mode's Filter asks of a station search (RADIO.md section 17)."""

from __future__ import annotations

import pytest

from stellody.domain.radio import (
    FACET_LIMIT,
    FACET_ORDER,
    StationQuery,
    facet_parameters,
)
from stellody.domain.radio_filter import (
    ANY_BITRATE,
    BITRATE_STEPS,
    StationFilter,
    capitalised,
)

ASKED = StationFilter(language="german", genre="jazz", codec="MP3", bitrate_min=128)


def test_an_empty_filter_asks_nothing() -> None:
    query = StationQuery(countrycode="DE")
    assert StationFilter().is_open
    assert StationFilter().applied_to(query) == query
    assert StationFilter().worded() == ""


def test_a_filter_asks_its_fields_of_the_search() -> None:
    """FR-R67: one genre, the country left as the flag chose it."""
    query = ASKED.applied_to(StationQuery(countrycode="DE", offset=0))
    assert query.countrycode == "DE"
    assert (query.language, query.tags, query.codec, query.bitrate_min) == (
        "german",
        ("jazz",),
        "MP3",
        128,
    )
    assert not ASKED.is_open


def test_the_next_page_keeps_the_filter() -> None:
    query = ASKED.applied_to(StationQuery(countrycode="DE")).next_page()
    assert query.tags == ("jazz",) and query.bitrate_min == 128


def test_a_filter_is_worded_as_a_listener_would_say_it() -> None:
    assert ASKED.worded() == "Jazz, German, MP3, at least 128 kbps"
    assert StationFilter(genre="pop").worded() == "Pop"


@pytest.mark.parametrize(
    ("name", "shown"),
    [("english", "English"), ("MP3", "MP3"), ("aac+", "Aac+"), ("", "")],
)
def test_a_name_is_shown_with_its_first_letter_raised_only(
    name: str, shown: str
) -> None:
    assert capitalised(name) == shown


@pytest.mark.parametrize("kbps", [1, 100, 999])
def test_a_bitrate_off_the_steps_is_refused(kbps: int) -> None:
    with pytest.raises(ValueError):
        StationFilter(bitrate_min=kbps)


def test_the_steps_start_at_any() -> None:
    assert BITRATE_STEPS[0] == ANY_BITRATE
    assert list(BITRATE_STEPS) == sorted(BITRATE_STEPS)


def test_a_facet_list_is_asked_biggest_first_and_limited() -> None:
    """FR-R12: plainly asked, the tag list was alphabetical and cut short."""
    asked = dict(facet_parameters())
    assert asked["order"] == FACET_ORDER
    assert asked["reverse"] == "true"
    assert asked["limit"] == str(FACET_LIMIT)
