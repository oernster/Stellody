"""The sizes the stylesheet draws with, in one place for both its halves.

`theme.py` builds most of the sheet and `theme_panels.py` the rest; each reads
its sizes from here so the two cannot come to disagree about a radius or a
ring. `theme.py` re-exports the ones the rest of the interface asks it for.
`HALF` is not here: invariant 22 gives it one home, `theme.py`.
"""

from __future__ import annotations

FOCUS_WIDTH_PX = 2
RADIUS_PX = 4
HAIRLINE_PX = 1
# A label that carries its own fill needs its text held off the edge of it,
# else the first letter sits against the corner. Every widget here is painted
# by the blanket QWidget rule, so a label reads as a filled rectangle whether
# or not anybody meant it to; where that rectangle is deliberate, it is given
# this breathing room and the house radius rather than left as a hard box.
LABEL_PAD_PX = 8
# The progress bar is as tall as a tray button, so the house radius on a shape
# that size reads as a square with the corners filed. Three times it, so the bar
# reads as a rounded track rather than as a block. The fill sits inside the
# groove's own border, so it is rounded one pixel tighter and the two curves
# stay concentric instead of the fill's corner poking through.
PROGRESS_RADIUS_PX = RADIUS_PX * 3
PROGRESS_FILL_RADIUS_PX = PROGRESS_RADIUS_PX - HAIRLINE_PX
