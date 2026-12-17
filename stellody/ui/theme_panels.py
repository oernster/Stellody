"""The stylesheet's rules for the window's panels and the album pane's labels.

Split from `theme.py`, which joins these on to the rest of the sheet, when it
reached the module limit's danger band: the status bar, the progress bars,
the scroll bars and the labels heading the open album. Each reads its colours
from the palette it is handed and its sizes from `theme_metrics.py`.
"""

from __future__ import annotations

from stellody.ui.palette import Palette
from stellody.ui.theme_metrics import (
    HAIRLINE_PX,
    LABEL_PAD_PX,
    PROGRESS_FILL_RADIUS_PX,
    PROGRESS_RADIUS_PX,
    RADIUS_PX,
)

# The Discover dialog's walled-off Include choices. FR-D85.
INCLUDE_BOX = "IncludeBox"


def panel_rules(colour: Palette) -> str:
    """The panels' share of the stylesheet, in the colours of one appearance."""
    return f"""
    QStatusBar {{
        background-color: {colour.surface};
        border-top: 1px solid {colour.border};
        color: {colour.text_muted};
    }}
    /* The writing crosses both halves of the bar, so one colour has to
       carry against the groove AND against the fill. The accent as a fill
       left it at 1.3 to 1, which is not writing at all. */
    QProgressBar {{
        background-color: {colour.progress_groove};
        border: 1px solid {colour.border};
        border-radius: {PROGRESS_RADIUS_PX}px;
        text-align: center;
        color: {colour.on_progress};
    }}
    /* The filled part carries its own outline. The fill is dark enough for
       the writing to read over it, which leaves it close to a groove that is
       nearly black, so the line is what says where the fill ends. */
    /* The bar draws its own writing, in two places, so the colour reaches it
       as a property rather than as `color`. The one home for the value is
       still the palette. */
    QProgressBar#DiscoveryBar {{
        qproperty-writingColour: {colour.on_progress};
    }}
    QProgressBar::chunk {{
        background-color: {colour.progress_fill};
        border: {HAIRLINE_PX}px solid {colour.progress_edge};
        border-radius: {PROGRESS_FILL_RADIUS_PX}px;
    }}
    QScrollBar:vertical, QScrollBar:horizontal {{
        background-color: {colour.window};
        border: 0px;
    }}
    QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
        background-color: {colour.border};
        border-radius: {RADIUS_PX}px;
        min-height: 28px;
        min-width: 28px;
    }}
    QScrollBar::add-line, QScrollBar::sub-line {{
        height: 0px;
        width: 0px;
    }}
    QLabel#AlbumTitle, QLabel#AlbumArtist, QLabel#AlbumRatingCaption {{
        padding-left: {LABEL_PAD_PX}px;
        padding-right: {LABEL_PAD_PX}px;
    }}
    /* The title and the artist are two labels reading as one block, so the
       radius goes on the outside of the pair: the top corners on the upper
       one, the bottom corners on the lower. Rounding each of them in full
       would pinch the join between them into an hourglass. */
    QLabel#AlbumTitle {{
        border-top-left-radius: {RADIUS_PX}px;
        border-top-right-radius: {RADIUS_PX}px;
    }}
    QLabel#AlbumArtist {{
        border-bottom-left-radius: {RADIUS_PX}px;
        border-bottom-right-radius: {RADIUS_PX}px;
    }}
    QLabel#AlbumRatingCaption {{
        border-radius: {RADIUS_PX}px;
    }}
    /* A plain outline and no fill: it marks the choices off from the genres
       around them and takes no focus, so it never wears the ring. */
    QFrame#{INCLUDE_BOX} {{
        border: 1px solid {colour.border};
        border-radius: {RADIUS_PX}px;
    }}
    QLabel[role="muted"] {{
        color: {colour.text_muted};
    }}
    QLabel[role="warning"] {{
        color: {colour.warning};
    }}
    """
