"""The Discover dialog's choices, as remembered and as written down. FR-D85.

The Include boxes, with the fewest tracks beside them since FR-D100.

Split out of `discovering.py` when the boxes took it over the line cap. What is
here is everything about the choices that is not drawing them: where each is
kept between openings, how a choice never kept is read and how a run's choices
are said in the diary.
"""

from __future__ import annotations

from typing import Protocol

from stellody.domain.album_length import ANY_LENGTH, DEFAULT_FEWEST_TRACKS
from stellody.domain.including import Including
from stellody.ui.fewest_field import MOST_TRACKS
from stellody.ui.settings_keys import (
    FALSE,
    SETTING_DISCOVER_COMPILATIONS,
    SETTING_DISCOVER_CREDITS,
    SETTING_DISCOVER_EPS,
    SETTING_DISCOVER_FEWEST_TRACKS,
    SETTING_DISCOVER_MIXES,
    SETTING_DISCOVER_SERIES,
    SETTING_DISCOVER_UNSTATED,
    TRUE,
)

# What a run took in beyond the albums, for the diary line saying it started.
TOOK_IN = "; with {parts}"
CREDITS_NOTED = "artists on compilations"
SERIES_NOTED = "other volumes of series"
NO_MIXES_NOTED = "no DJ mixes"
# Said only where EPs were offered, since leaving them out is the default.
# FR-D101.
EPS_NOTED = "EPs"
# Said only where there is a minimum. FR-D100.
FEWEST_NOTED = "albums of {fewest} tracks or more"
# Said only where it changes anything, which is while there is a minimum.
UNSTATED_NOTED = "albums of unstated length"
PARTS_JOINED = ", "


class Settings(Protocol):
    """The two things the choices need of the settings store."""

    def get_setting(self, key: str, default: str = "") -> str: ...

    def set_setting(self, key: str, value: str) -> None: ...


def included_from(settings: Settings) -> Including:
    """The three boxes as they were last left. FR-D51, FR-D85.

    A choice never written takes the one box it split from, which meant both
    artists and series; DJ mixes start offered, as FR-D80 asked.
    """
    old = settings.get_setting(SETTING_DISCOVER_COMPILATIONS, FALSE)

    def read(key: str, otherwise: str) -> bool:
        return settings.get_setting(key, otherwise) == TRUE

    return Including(
        credits=read(SETTING_DISCOVER_CREDITS, old),
        series=read(SETTING_DISCOVER_SERIES, old),
        mixes=read(SETTING_DISCOVER_MIXES, TRUE),
        fewest_tracks=_fewest_from(settings),
        unstated=read(SETTING_DISCOVER_UNSTATED, FALSE),
        eps=read(SETTING_DISCOVER_EPS, FALSE),
    )


def _fewest_from(settings: Settings) -> int:
    """The fewest tracks as last left; the default where none is usable."""
    written = settings.get_setting(SETTING_DISCOVER_FEWEST_TRACKS, "")
    try:
        fewest = int(written)
    except ValueError:
        return DEFAULT_FEWEST_TRACKS
    return fewest if ANY_LENGTH <= fewest <= MOST_TRACKS else DEFAULT_FEWEST_TRACKS


def remember_including(settings: Settings, including: Including) -> None:
    """Keep the choices as they were left, so the dialog opens that way."""
    for key, ticked in (
        (SETTING_DISCOVER_CREDITS, including.credits),
        (SETTING_DISCOVER_SERIES, including.series),
        (SETTING_DISCOVER_MIXES, including.mixes),
        (SETTING_DISCOVER_UNSTATED, including.unstated),
        (SETTING_DISCOVER_EPS, including.eps),
    ):
        settings.set_setting(key, TRUE if ticked else FALSE)
    settings.set_setting(SETTING_DISCOVER_FEWEST_TRACKS, str(including.fewest_tracks))


def widened_by(including: Including) -> str:
    """What a run took in, as the end of the diary line; empty for nothing."""
    parts = [
        words
        for words, said in (
            (CREDITS_NOTED, including.credits),
            (SERIES_NOTED, including.series),
            (NO_MIXES_NOTED, not including.mixes),
            (EPS_NOTED, including.eps),
            (
                FEWEST_NOTED.format(fewest=including.fewest_tracks),
                including.fewest_tracks > ANY_LENGTH,
            ),
            (
                UNSTATED_NOTED,
                including.unstated and including.fewest_tracks > ANY_LENGTH,
            ),
        )
        if said
    ]
    return TOOK_IN.format(parts=PARTS_JOINED.join(parts)) if parts else ""
