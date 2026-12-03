"""Text written atomically: the M3U export's writer (RADIO.md FR-R35)."""

from __future__ import annotations

import pathlib

import pytest

from stellody.infrastructure import atomic
from stellody.infrastructure.atomic import PENDING_SUFFIX, written_text

TEXT = "#EXTM3U\n#EXTINF:-1,Jazz FM\nhttps://jazz.example/live.mp3\n"


def test_text_lands_whole_under_its_name(tmp_path: pathlib.Path) -> None:
    target = tmp_path / "out.m3u"
    written_text(str(target), TEXT)
    assert target.read_text(encoding=atomic.ENCODING) == TEXT
    assert not (tmp_path / f"out.m3u{PENDING_SUFFIX}").exists()


def test_a_refused_move_leaves_the_old_file_alone(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "out.m3u"
    target.write_text("before", encoding=atomic.ENCODING)

    def refused(_source, _destination) -> None:
        raise PermissionError("refused")

    monkeypatch.setattr(atomic.os, "replace", refused)
    with pytest.raises(OSError):
        written_text(target, TEXT)
    assert target.read_text(encoding=atomic.ENCODING) == "before"


def test_a_folder_that_is_not_there_is_refused(tmp_path: pathlib.Path) -> None:
    with pytest.raises(OSError):
        written_text(tmp_path / "missing" / "out.m3u", TEXT)
