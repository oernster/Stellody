# Development

Building Stellody on each platform and cutting a release. What it does is in
[`README.md`](README.md), how it is built in [`ARCHITECTURE.md`](ARCHITECTURE.md),
how it is tested in [`TESTING.md`](TESTING.md).

## Tools

Beyond the stack in [`README.md`](README.md#stack):

| Concern | Choice |
|---|---|
| Decode routing | PyAV takes `PACKET_SUFFIXES`; soundfile the rest |
| Device lists | Windows' endpoint enumeration and notifications (ctypes over COM) on Windows, Qt Multimedia elsewhere; on Linux PortAudio's `pulse` device with `PULSE_SINK` |
| Buffers | numpy |
| Checks | black, flake8, ruff, pytest, pytest-cov, pytest-qt, pytest-xdist |
| Icons and shipped assets | Pillow, a build dependency everywhere |

`requirements.txt` pins the runtime exactly; `tests/structural/test_environment.py`
fails when an installed version differs. `requirements-dev.txt` reads it and
adds the tools with floors. The venv is `venv` at the repository root.

## Building

Each platform builds on itself. `buildexe.py`, `buildinstaller.py` and
`builddmg.py` stop unless the installed Nuitka is at least `NUITKA_MINIMUM` and
below `NUITKA_CEILING`.

**What every build ships.** `stage_assets` in `buildexe.py` writes a trimmed
copy of `assets/` into `installer/payload/assets-stage`: no
`OTHER_PLATFORM_ASSETS`; each PNG capped at `icon_edge_px()`; flags capped at
`art_edge_px()` and saved as lossless WebP. Values are read from the source by
`source_constant` rather than imported, so staging needs Pillow alone.
`exclusions()` leaves out `UNUSED_QT_LIBRARIES`, `UNUSED_AUDIO_LIBRARIES` and
`UNUSED_MODULES` from every Nuitka build. All four builds carry `LICENSE`, both
licence texts and `THIRD-PARTY-NOTICES.txt`
(`tests/structural/test_licences_shipped.py`); a changed runtime pin means
restating that library's version, source address and notice there.

**Windows**

```powershell
python buildexe.py
python buildinstaller.py
```

`buildexe.py` stamps the site, stages the assets and compiles one file on every
core (`--standalone` gives a directory bundle, quicker to inspect).
`buildinstaller.py` stamps the site, zips the built application as a payload
and compiles the setup program around it into
`dist-installer\StellodySetup.exe`; the setup program carries only
`SETUP_ASSETS` and does not follow `SETUP_UNFOLLOWED`. Both pass
`DECIDED_OPTIONS`. Nuitka's warning that expected Qt files are missing names
the files `UNUSED_QT_LIBRARIES` leaves out, so it is expected.

**macOS**

```
python builddmg.py
```

Checks platform, dependencies, staged assets and notarization credentials;
stamps the site; compiles; moves data into `Contents/Resources`; strips the
object files in PySide6's QML plugins; signs, notarizes and staples the
application, then builds, signs, notarizes, staples and verifies the disk
image. The credential is a keychain profile stored once with
`xcrun notarytool store-credentials Stellody`; `ALLOW_UNNOTARIZED=1` skips
notarizing for local testing only.

**Linux**

```
./build_flatpak.sh
./clean_flatpak.sh
```

Fetches wheels and sources, stages the assets in a throwaway Pillow-only
environment (`.flatpak-stage-venv`), then builds offline, compiling PortAudio
and the Kerberos client library into the bundle. It produces
`stellody.flatpak`. The cleaner uninstalls and removes what the build wrote at
the root; `--purge-data` also removes the listener's data.

## Generated assets and the site

- `python generate_icons.py` derives every icon and the site's favicons from
  `assets/application-icon.png`.
- `stamp_version.py` writes `VERSION` into each version token under `docs/` and
  hashes each local stylesheet and script link.
- `stamp_sitemap.py` dates each page in `docs/sitemap.xml` from its last commit.

The Windows and macOS builds run both stamps; the Flatpak build runs neither,
so after a bump made without them run `python stamp_version.py` and
`python stamp_sitemap.py`. `docs/` is served by GitHub Pages from `main` at
[stellody.co.uk](https://stellody.co.uk/); pushing `main` publishes it.

## Versioning and releases

`VERSION` is the only home of the version string: the application reads it at
start (`stellody/shared/version.py`), the builds read it and the site is
stamped from it; no markdown file carries one. A `VERSION` already ahead of the
newest tag has had its bump.

To release: the gate is green (`.\gate.ps1`, exit code zero); the notes are in
`NOTES.md` (ignored by git, the pending release alone); the tag and the GitHub
release are Oliver's.
