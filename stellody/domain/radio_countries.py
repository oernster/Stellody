"""The countries Radio mode offers by flag (RADIO.md section 9, item 14).

A country is chosen by its flag rather than from a list (Oliver's ruling), so
the countries on offer are the flags there are. Each is named here in English
(internationalisation is not planned) beside the ISO 3166 code the directory
files a station's country under (`Station.countrycode`, upper case).

The names come from this table rather than from the flag pictures' file
names: two of those are misspelt, which a listener must never read. Which
picture belongs to which code is `shared/resources.py`'s to say, since a file
name is an asset's business rather than the domain's.

The every-country tile leads the grid and narrows nothing, so its code is
empty: a search with no country is a search of every country.
"""

from __future__ import annotations

from dataclasses import dataclass

# What narrows nothing: the directory searches every country without one.
EVERY_COUNTRY_CODE = ""


@dataclass(frozen=True, slots=True)
class Country:
    """One country a listener can pick: its directory code and English name."""

    code: str
    name: str


EVERY_COUNTRY = Country(code=EVERY_COUNTRY_CODE, name="Every country")

# In the order a listener reads them: alphabetical by English name.
FLAGGED_COUNTRIES: tuple[Country, ...] = (
    Country(code="AU", name="Australia"),
    Country(code="CA", name="Canada"),
    Country(code="DE", name="Germany"),
    Country(code="IN", name="India"),
    Country(code="IE", name="Ireland"),
    Country(code="JM", name="Jamaica"),
    Country(code="MY", name="Malaysia"),
    Country(code="NL", name="Netherlands"),
    Country(code="NZ", name="New Zealand"),
    Country(code="NG", name="Nigeria"),
    Country(code="PH", name="Philippines"),
    Country(code="SG", name="Singapore"),
    Country(code="ZA", name="South Africa"),
    Country(code="SE", name="Sweden"),
    Country(code="AE", name="United Arab Emirates"),
    Country(code="GB", name="United Kingdom"),
    Country(code="US", name="United States"),
)


def flag_tiles() -> tuple[Country, ...]:
    """What the flag grid shows, in order: every country, then each one."""
    return (EVERY_COUNTRY, *FLAGGED_COUNTRIES)
