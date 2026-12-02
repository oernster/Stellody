"""The flag pictures: one for every country on offer; nothing besides.

The names a listener reads come from the domain's table; which file is whose
flag comes from `resources.FLAG_FILES`. These hold the two to each other and
to what is actually in `assets/flags/`, so a flag added, dropped or renamed
on one side alone fails here rather than as a blank tile.
"""

from __future__ import annotations

import pathlib

from stellody.domain.radio_countries import FLAGGED_COUNTRIES, flag_tiles
from stellody.shared import resources

FLAGS_ON_DISK = (
    pathlib.Path(resources.__file__).resolve().parents[2]
    / resources.ASSETS_DIR
    / resources.FLAGS_DIR
)


def test_every_country_on_offer_has_a_flag_named() -> None:
    assert set(resources.FLAG_FILES) == {country.code for country in FLAGGED_COUNTRIES}


def test_every_flag_on_disk_is_one_on_offer() -> None:
    on_disk = {path.name for path in FLAGS_ON_DISK.iterdir() if path.is_file()}
    assert on_disk == set(resources.FLAG_FILES.values()) | {resources.WORLD_FLAG}


def test_every_tile_finds_its_picture() -> None:
    assert all(resources.flag_path(country.code) for country in flag_tiles())


def test_the_every_country_tile_is_the_world() -> None:
    assert resources.flag_path("") == resources.world_icon_path()


def test_a_code_with_no_flag_finds_none() -> None:
    assert resources.flag_path("XX") is None
