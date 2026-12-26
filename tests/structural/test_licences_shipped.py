"""Every build carries the licences it is distributed under.

The Flatpak once shipped `LICENSE` alone, so on Linux the Help menu had no
licence text to show while the GPL asks for a copy to travel with the program.
No build carried the notices the bundled libraries ask to have reproduced. Four
build scripts each name the files they ship, so this holds all four to one list.

The notices state versions, which a changed pin would quietly make false; each
runtime pin is therefore looked for there by name and version.
"""

from __future__ import annotations

import fnmatch
import re

import pytest
from conftest import REPO_ROOT

import builddmg
import buildexe
import buildinstaller
from stellody.shared import resources

SHIPPED = (
    "LICENSE",
    resources.MODEL_LICENCE,
    resources.UI_LICENCE,
    resources.THIRD_PARTY_NOTICES,
)
FLATPAK_SCRIPT = REPO_ROOT / "build_flatpak.sh"
# The one command copying the application itself into the Flatpak.
FLATPAK_COPY = re.compile(r"- cp -r main\.py .*?/app/share/", re.DOTALL)
FLATPAK_LICENCE = re.compile(r"<project_license>(.*?)</project_license>")
PORTAUDIO = "_sounddevice_data/portaudio-binaries/"


@pytest.mark.parametrize("build", (buildexe, buildinstaller, builddmg))
def test_each_nuitka_build_ships_every_licence_file(build) -> None:
    named = {item.name for item in build.DATA_FILES}
    assert set(SHIPPED) <= named


def test_the_flatpak_ships_every_licence_file() -> None:
    copied = FLATPAK_COPY.search(FLATPAK_SCRIPT.read_text(encoding="utf-8"))
    assert copied is not None
    assert set(SHIPPED) <= set(copied.group(0).split())


def test_the_flatpak_states_the_licences_the_licence_file_states() -> None:
    """Neither licence is granted "or later", so the metadata must not say so."""
    stated = FLATPAK_LICENCE.search(FLATPAK_SCRIPT.read_text(encoding="utf-8"))
    assert stated is not None
    assert stated.group(1) == "GPL-3.0-only AND LGPL-3.0-only"


@pytest.mark.parametrize("name", SHIPPED)
def test_every_licence_file_is_there_to_ship(name: str) -> None:
    assert (REPO_ROOT / name).is_file()


def test_the_notices_name_every_runtime_pin_at_its_version() -> None:
    notices = resources.third_party_notices_path()
    assert notices is not None
    said = notices.read_text(encoding="utf-8").casefold()
    pins = [
        line.split("==")
        for line in (REPO_ROOT / "requirements.txt")
        .read_text(encoding="utf-8")
        .splitlines()
        if "==" in line and not line.startswith("#")
    ]
    assert pins
    # PyAV is distributed as `av`, so it is named here by its own name.
    names = {"av": "pyav"}
    for name, version in pins:
        called = names.get(name, name).casefold()
        found = re.search(
            rf"^{called}\b[^\n]*\b{re.escape(version)}\b", said, re.MULTILINE
        )
        assert found, f"{name} {version} is not in {notices.name}"


def test_the_asio_library_is_left_out_and_the_one_used_is_not() -> None:
    patterns = buildexe.UNUSED_AUDIO_LIBRARIES

    def left_out(library: str) -> bool:
        return any(fnmatch.fnmatch(PORTAUDIO + library, each) for each in patterns)

    assert left_out("libportaudio64bit-asio.dll")
    assert not left_out("libportaudio64bit.dll")
    assert not left_out("libportaudio.dylib")
    assert all(f"--noinclude-dlls={each}" in buildexe.exclusions() for each in patterns)
