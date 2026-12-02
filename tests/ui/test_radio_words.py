"""What the foot says about the radio (RADIO.md FR-R58)."""

from __future__ import annotations

import pytest
from radio_support import station

from stellody.application.radio_playing import RadioStatus
from stellody.domain.streaming import NowPlaying, StreamState
from stellody.ui.radio_words import none_found, station_line

NAME = "Station 1"


def _status(state, said=None, reason="") -> RadioStatus:
    return RadioStatus(station=station(1), state=state, now_playing=said, reason=reason)


@pytest.mark.parametrize(
    ("status", "connecting", "expected"),
    [
        (RadioStatus(station=None, state=StreamState.STOPPED), None, ""),
        (_status(StreamState.STOPPED), None, ""),
        (_status(StreamState.STOPPED), station(1), f"Connecting to {NAME}"),
        (_status(StreamState.CONNECTING), None, f"Connecting to {NAME}"),
        (_status(StreamState.RECONNECTING), None, f"Reconnecting to {NAME}"),
        (_status(StreamState.LIVE), None, f"Playing: {NAME}"),
        (
            _status(StreamState.LIVE, NowPlaying("A - B", "A", "B")),
            None,
            f"Playing: B, A on {NAME}",
        ),
        (
            _status(StreamState.LIVE, NowPlaying("News", "", "News")),
            None,
            f"Playing: News on {NAME}",
        ),
        (
            _status(StreamState.FAILED, reason="the stream ended"),
            None,
            f"{NAME} stopped: the stream ended",
        ),
    ],
)
def test_the_line_for_each_state(status, connecting, expected) -> None:
    assert station_line(status, connecting) == expected


def test_nothing_found_names_the_filter_where_one_is_on() -> None:
    """FR-R53 and FR-R69."""
    assert none_found("Germany", "") == "No stations found in Germany"
    assert none_found("Germany", "jazz") == (
        "No stations in Germany match the filter: jazz"
    )
