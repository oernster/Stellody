"""What every packaged build ships of Radio mode's pictures (RADIO.md FR-R49).

`stage_assets` writes the copy of `assets/` that the Windows, macOS and Flatpak
builds all ship. It once copied only the files at the top of the folder and
scaled every picture to the tray's icon edge, which would have shipped no
flags at all; it also left out the way back to the library as a master only
another platform read.
"""

from __future__ import annotations

import math
import pathlib

import pytest
from PIL import Image

import buildexe
from stellody.shared import resources
from stellody.ui.covering import CoverSize
from stellody.ui.interface_scale import INTERFACE_SCALE


@pytest.fixture(scope="module")
def staged(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    """One real staging run, shared by every check here."""
    return buildexe.stage_assets(tmp_path_factory.mktemp("stage") / "assets")


def test_the_art_edge_is_the_largest_sleeve_at_the_largest_scale() -> None:
    expected = max(CoverSize) * INTERFACE_SCALE * buildexe.WINDOWS_MAX_DISPLAY_SCALE
    assert buildexe.art_edge_px() == math.ceil(expected)


def test_every_flag_ships(staged: pathlib.Path) -> None:
    shipped = {path.name for path in (staged / resources.FLAGS_DIR).iterdir()}
    assert shipped == set(resources.FLAG_FILES.values()) | {resources.WORLD_FLAG}


def test_a_flag_is_held_to_the_art_edge(staged: pathlib.Path) -> None:
    for path in (staged / resources.FLAGS_DIR).iterdir():
        with Image.open(path) as picture:
            assert max(picture.size) <= buildexe.art_edge_px()


def test_the_way_back_ships(staged: pathlib.Path) -> None:
    assert (staged / resources.PLAYER_MODE_ICON).is_file()


def test_a_named_set_ships_no_folders(tmp_path: pathlib.Path) -> None:
    """The setup program stages a few names; it draws no flags."""
    staged = buildexe.stage_assets(tmp_path / "assets", (resources.INFO_ICON,))
    assert {path.name for path in staged.iterdir()} == {resources.INFO_ICON}
