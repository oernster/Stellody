"""What every packaged build ships of Radio mode's pictures (RADIO.md FR-R49).

`stage_assets` writes the copy of `assets/` that the Windows, macOS and Flatpak
builds all ship. It once copied only the files at the top of the folder and
scaled every picture to the tray's icon edge, which would have shipped no
flags at all; it also left out the way back to the library as a master only
another platform read.
"""

from __future__ import annotations

import pathlib

import pytest
from PIL import Image
from PySide6.QtGui import QImageReader

import buildexe
from stellody.infrastructure.artwork import THUMBNAIL_PX
from stellody.shared import resources

# Compared with an alpha channel, so a transparent edge that moved would show.
RGBA = "RGBA"


@pytest.fixture(scope="module")
def staged(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    """One real staging run, shared by every check here."""
    return buildexe.stage_assets(tmp_path_factory.mktemp("stage") / "assets")


def test_the_art_edge_is_the_size_album_artwork_is_kept_at() -> None:
    assert buildexe.art_edge_px() == THUMBNAIL_PX


def _stems() -> set[str]:
    return set(resources.FLAG_FILES.values()) | {resources.WORLD_FLAG}


def test_every_flag_ships_as_webp(staged: pathlib.Path) -> None:
    shipped = {path.name for path in (staged / resources.FLAGS_DIR).iterdir()}
    assert shipped == {f"{stem}{resources.SHIPPED_FLAG_SUFFIX}" for stem in _stems()}


def test_a_flag_is_held_to_the_art_edge(staged: pathlib.Path) -> None:
    for path in (staged / resources.FLAGS_DIR).iterdir():
        with Image.open(path) as picture:
            assert max(picture.size) <= buildexe.art_edge_px()


def test_a_shipped_flag_holds_the_masters_pixels_exactly(
    staged: pathlib.Path,
) -> None:
    """Lossless, so the change of format changes nothing anybody can see."""
    masters = buildexe.ASSETS_DIR / resources.FLAGS_DIR
    for stem in _stems():
        expected = buildexe.fitted(
            masters / f"{stem}{resources.MASTER_FLAG_SUFFIX}", buildexe.art_edge_px()
        )
        shipped = (
            staged / resources.FLAGS_DIR / f"{stem}{resources.SHIPPED_FLAG_SUFFIX}"
        )
        # Every byte, rather than ImageChops' bounding box: that box is read
        # off the alpha channel alone, so a lossy flag passed it (measured).
        with Image.open(shipped) as picture:
            assert (
                picture.convert(RGBA).tobytes() == expected.convert(RGBA).tobytes()
            ), stem


def test_qt_reads_a_shipped_flag(application, staged: pathlib.Path) -> None:
    """Through the image plugin every build already carries for WebP sleeves."""
    shipped = (
        staged / resources.FLAGS_DIR / f"{resources.WORLD_FLAG}"
        f"{resources.SHIPPED_FLAG_SUFFIX}"
    )
    image = QImageReader(str(shipped)).read()
    assert not image.isNull()
    assert max(image.width(), image.height()) == buildexe.art_edge_px()


def test_the_way_back_ships(staged: pathlib.Path) -> None:
    assert (staged / resources.PLAYER_MODE_ICON).is_file()


def test_a_named_set_ships_no_folders(tmp_path: pathlib.Path) -> None:
    """The setup program stages a few names; it draws no flags."""
    staged = buildexe.stage_assets(tmp_path / "assets", (resources.INFO_ICON,))
    assert {path.name for path in staged.iterdir()} == {resources.INFO_ICON}
