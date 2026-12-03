"""What the two Nuitka builds are told; what the setup program can reach.

Nuitka compiles an import wherever it is written, inside a function as much as
at the top of a module, so the graph walked here is every import statement at
any depth rather than what one run happens to execute. Measured on 2026-12-02:
the setup program executes none of the audio libraries, yet its build carried
all of them, because `stellody/__init__.py` names the composition root inside
`main()`.
"""

from __future__ import annotations

import ast
import pathlib
from collections import deque

import pytest

import buildexe
import buildinstaller

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOCAL_PACKAGES = ("stellody", "installer")
SETUP_ENTRY = "installer.app"
REQUIREMENTS = ROOT / "requirements.txt"
# The setup program's own window is Qt, so the toolkit is the one runtime
# requirement it is meant to carry.
SETUP_TOOLKIT = "PySide6"
PINNED = "=="
COMMENT = "#"


def _runtime_libraries() -> set[str]:
    """Every pinned runtime requirement but the toolkit, by import name.

    Each of these imports under the name it is installed by, which the
    reachability test below relies on: a library renamed on import would be
    missed rather than caught.
    """
    names = set()
    for line in REQUIREMENTS.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith(COMMENT):
            names.add(line.split(PINNED)[0])
    return names - {SETUP_TOOLKIT}


def _source(module: str) -> pathlib.Path | None:
    base = ROOT.joinpath(*module.split("."))
    for candidate in (base.with_suffix(".py"), base / "__init__.py"):
        if candidate.is_file():
            return candidate
    return None


def _imports(module: str) -> set[str]:
    """Every module one module names, with each of its parent packages."""
    path = _source(module)
    if path is None:
        return set()
    package = module if path.name == "__init__.py" else module.rpartition(".")[0]
    named: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            named.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                parts = package.split(".")
                anchor = ".".join(parts[: len(parts) - node.level + 1])
                base = f"{anchor}.{node.module}" if node.module else anchor
            else:
                base = node.module or ""
            named.add(base)
            named.update(
                f"{base}.{alias.name}"
                for alias in node.names
                if _source(f"{base}.{alias.name}") is not None
            )
    return {
        ".".join(name.split(".")[: depth + 1])
        for name in named
        for depth in range(len(name.split(".")))
    }


def _walk(start: str, unfollowed: tuple[str, ...]) -> set[str]:
    """Every name imported on the way from `start`, not passing `unfollowed`."""
    seen = {start, *unfollowed}
    queue = deque([start])
    named: set[str] = set()
    while queue:
        for name in _imports(queue.popleft()):
            named.add(name)
            if name.split(".")[0] in LOCAL_PACKAGES and name not in seen:
                seen.add(name)
                queue.append(name)
    return named


def _reached(start: str, unfollowed: tuple[str, ...]) -> set[str]:
    """The top-level packages reachable from `start`, not passing `unfollowed`."""
    return {name.split(".")[0] for name in _walk(start, unfollowed)}


def _root_modules() -> set[str]:
    """The modules at the package's root: the composition root's halves."""
    package = ROOT / "stellody"
    return {
        f"stellody.{path.stem}"
        for path in package.glob("*.py")
        if path.name != "__init__.py"
    }


class TestTheSetupProgram:
    def test_it_reaches_no_runtime_library_but_its_toolkit(self) -> None:
        reached = _reached(SETUP_ENTRY, buildinstaller.SETUP_UNFOLLOWED)
        assert _runtime_libraries() & reached == set()
        assert SETUP_TOOLKIT in reached, "the walk saw its imports at all"

    def test_every_half_of_the_composition_root_it_names_is_cut(self) -> None:
        """Measured on 2026-12-02: with `launch.py` followed, the setup program
        reached 134 of the application's modules rather than 84, none of them a
        runtime library, so the test above could not see it."""
        named = _walk(SETUP_ENTRY, buildinstaller.SETUP_UNFOLLOWED)
        reached_roots = named & _root_modules()
        assert reached_roots, "the walk saw the composition root at all"
        assert reached_roots <= set(buildinstaller.SETUP_UNFOLLOWED)

    def test_without_the_cut_it_reaches_them_all(self) -> None:
        """The cut is what keeps them out; were it not needed, this says so."""
        assert _runtime_libraries() <= _reached(SETUP_ENTRY, ())

    def test_its_build_is_told_not_to_follow_the_cut(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
    ) -> None:
        monkeypatch.setattr(buildinstaller, "ASSETS_DIR", tmp_path / "absent")
        told = buildinstaller.command("1.0.0")
        for module in buildinstaller.SETUP_UNFOLLOWED:
            assert f"--nofollow-import-to={module}" in told


class TestTheDecidedOptions:
    def test_the_application_build_states_them(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
    ) -> None:
        monkeypatch.setattr(buildexe, "ASSETS_DIR", tmp_path / "absent")
        told = buildexe.command("1.0.0", onefile=True)
        assert set(buildexe.DECIDED_OPTIONS) <= set(told)
        assert not any(
            option.endswith(module)
            for option in told
            for module in buildinstaller.SETUP_UNFOLLOWED
        ), "the application needs what the setup program leaves out"

    def test_the_setup_build_states_them(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
    ) -> None:
        monkeypatch.setattr(buildinstaller, "ASSETS_DIR", tmp_path / "absent")
        assert set(buildexe.DECIDED_OPTIONS) <= set(buildinstaller.command("1.0.0"))
