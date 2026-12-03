"""Replacing a file's contents without ever leaving half of one behind.

Written beside the target and moved over it, so a half-written file never
exists under the name anything reads and a failed write leaves the last good
copy intact.

Its own module because several files need it: the discovery answer, the shop
list and the favourites exported as M3U. One implementation rather than
several, since a temporary suffix that drifted between them would be more
conventions to clean up after.
"""

from __future__ import annotations

import json
import os
import pathlib

# Written beside the file it replaces, so the move is on one filesystem and
# cannot half happen.
PENDING_SUFFIX = ".writing"
INDENT = 2
ENCODING = "utf-8"


def written_text(where: str | pathlib.Path, text: str) -> None:
    """Put this text where that is, atomically, else leave what is there alone."""
    target = pathlib.Path(where)
    pending = target.with_suffix(target.suffix + PENDING_SUFFIX)
    pending.write_text(text, encoding=ENCODING)
    os.replace(pending, target)


def written(where: pathlib.Path, content: object) -> None:
    """Put this as JSON where that is, atomically, else leave what is there."""
    written_text(where, json.dumps(content, indent=INDENT, ensure_ascii=False))
