"""Leaving the process at once, in a child process so the suite survives it.

Whether to leave at once is `left_with`'s decision, tested beside the launch
(`tests/ui/test_launch.py`). These hold how it is done: the code meant comes
out as the exit code.
"""

from __future__ import annotations

import pathlib
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
MEANT = 7
# What the child exits with if the call it was given returned instead.
FELL_THROUGH = 1
WAIT_S = 60


def _exit_code(call: str) -> int:
    """Run `call` in a fresh interpreter at the repository root."""
    script = (
        "from stellody.infrastructure import unwinding\n"
        f"unwinding.{call}({MEANT})\n"
        f"raise SystemExit({FELL_THROUGH})\n"
    )
    finished = subprocess.run(
        [sys.executable, "-c", script], cwd=REPO, timeout=WAIT_S, check=False
    )
    return finished.returncode


def test_leaving_at_once_leaves_with_the_code_meant() -> None:
    assert _exit_code("leave_at_once") == MEANT


@pytest.mark.skipif(sys.platform != "win32", reason="the kernel call is Windows'")
def test_the_kernel_ends_the_process_itself() -> None:
    """The call must end the process, not return and leave it to `os._exit`.

    With the handle left to ctypes' default type it returned, measured on
    2026-12-02; then `os._exit` ran, which crashed in 15 of 30 quits.
    """
    assert _exit_code("_terminate") == MEANT
