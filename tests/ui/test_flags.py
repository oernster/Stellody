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
    """The masters are PNG; a build ships them as WebP (`tests/test_staging.py`)."""
    on_disk = {path.name for path in FLAGS_ON_DISK.iterdir() if path.is_file()}
    stems = set(resources.FLAG_FILES.values()) | {resources.WORLD_FLAG}
    assert on_disk == {f"{stem}{resources.MASTER_FLAG_SUFFIX}" for stem in stems}


def test_the_shipped_form_is_found_before_the_master(
    tmp_path: pathlib.Path, monkeypatch
) -> None:
    """A build holds only the WebP; were both present, the WebP is what ships."""
    folder = tmp_path / resources.ASSETS_DIR / resources.FLAGS_DIR
    folder.mkdir(parents=True)
    for suffix in resources.FLAG_SUFFIXES:
        (folder / f"{resources.WORLD_FLAG}{suffix}").write_bytes(b"")
    monkeypatch.setattr(resources, "_roots", lambda: (tmp_path,))
    found = resources.world_icon_path()
    assert found is not None
    assert found.suffix == resources.SHIPPED_FLAG_SUFFIX


def test_a_build_with_only_the_shipped_form_finds_every_flag(
    tmp_path: pathlib.Path, monkeypatch
) -> None:
    folder = tmp_path / resources.ASSETS_DIR / resources.FLAGS_DIR
    folder.mkdir(parents=True)
    for stem in (*resources.FLAG_FILES.values(), resources.WORLD_FLAG):
        (folder / f"{stem}{resources.SHIPPED_FLAG_SUFFIX}").write_bytes(b"")
    monkeypatch.setattr(resources, "_roots", lambda: (tmp_path,))
    assert all(resources.flag_path(country.code) for country in flag_tiles())


def test_every_tile_finds_its_picture() -> None:
    assert all(resources.flag_path(country.code) for country in flag_tiles())


def test_the_every_country_tile_is_the_world() -> None:
    assert resources.flag_path("") == resources.world_icon_path()


def test_a_code_with_no_flag_finds_none() -> None:
    assert resources.flag_path("XX") is None
