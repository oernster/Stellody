"""The countries offered by flag: their order, their codes, their names."""

from __future__ import annotations

import re

from stellody.domain.radio_countries import (
    EVERY_COUNTRY,
    EVERY_COUNTRY_CODE,
    FLAGGED_COUNTRIES,
    flag_tiles,
)

# What the directory files a country under: two upper case letters.
ISO_CODE = re.compile(r"[A-Z]{2}")


def test_the_every_country_tile_leads_and_narrows_nothing() -> None:
    assert flag_tiles()[0] is EVERY_COUNTRY
    assert EVERY_COUNTRY.code == EVERY_COUNTRY_CODE == ""


def test_the_countries_follow_it_in_the_order_they_are_read() -> None:
    names = [country.name for country in FLAGGED_COUNTRIES]
    assert flag_tiles()[1:] == FLAGGED_COUNTRIES
    assert names == sorted(names)


def test_each_country_has_its_own_directory_code() -> None:
    codes = [country.code for country in FLAGGED_COUNTRIES]
    assert all(ISO_CODE.fullmatch(code) for code in codes)
    assert len(set(codes)) == len(codes)


def test_the_misspelt_file_names_never_reach_a_name() -> None:
    """Two flag files are misspelt; the names a listener reads are not."""
    names = {country.name for country in FLAGGED_COUNTRIES}
    assert {"Philippines", "South Africa"} <= names
    assert not names & {"Phillipines", "South Africe"}
