"""The fallback tile for a station without a logo (RADIO.md FR-R37)."""

from __future__ import annotations

import pytest
from PySide6.QtGui import QColor

from stellody.ui.covering import COVER_SIZES
from stellody.ui.palette import Mode, palette_for
from stellody.ui.station_tiles import fallback_tile

NAME = "Jazz FM"


@pytest.mark.parametrize("size", COVER_SIZES)
@pytest.mark.parametrize("mode", list(Mode))
def test_a_tile_is_the_art_size_in_the_appearance_s_colours(
    application, size, mode
) -> None:
    palette = palette_for(mode)
    image = fallback_tile(NAME, int(size), palette).toImage()
    assert (image.width(), image.height()) == (int(size), int(size))
    edge = int(size) // 2
    # Beside the letters, inside the rounded corners: the accent itself.
    assert image.pixelColor(edge, edge // 8) == QColor(palette.accent)
    # Somewhere in the middle the letters are drawn in the colour on accent.
    letters = QColor(palette.on_accent)
    middle = [
        image.pixelColor(x, y)
        for x in range(edge // 2, edge + edge // 2)
        for y in range(edge // 2, edge + edge // 2)
    ]
    assert letters in middle
