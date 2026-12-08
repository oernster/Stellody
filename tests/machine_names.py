"""Names the whole machine shares, made this test process's own.

A system semaphore, a shared memory segment and a local socket are named for
the machine rather than the process. Run in parallel workers (`pytest -n
auto`), two workers holding the same name claimed each other's: measured
2026-12-08, a first copy was refused its own claim. The process id keeps each
worker to names of its own.
"""

from __future__ import annotations

import os


def own(name: str) -> str:
    """`name`, made this process's alone."""
    return f"{name}.{os.getpid()}"
