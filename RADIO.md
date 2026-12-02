# Radio mode

Codebase notes for the Radio mode milestone in `PLAN.md`: what the existing
code is, read from the source and measured where the plan turns on behaviour.
This file grows into the Radio mode specification as the phases land. Where it
and the code disagree, the code wins. Section 9 lists every place the plan
meets a rule already settled; an item open there is changed only once Oliver
has ruled on it.

## 1. Stack

| Concern | What the repository uses |
|---|---|
| Language | Python, `requires-python = ">=3.13"` (`pyproject.toml`); the venv runs 3.13 |
| Interface | PySide6 widgets; no QML. Pinned in `requirements.txt` |
| Audio | soundfile (libsndfile) and PyAV (FFmpeg) to decode; sounddevice (PortAudio) to play; numpy between them |
| Tags | mutagen |
| Storage | SQLite through `sqlite3`; JSON files for discovery and shops |
| Network today | `PySide6.QtNetwork` (`fetching.py`, `cover_search.py`), `urllib` (`update_source.py`) |
| Tests | pytest, pytest-cov, pytest-qt; no mocking library, Qt never mocked (`TESTING.md`) |
| Style | black (88, py313), flake8 (`setup.cfg`), ruff; all three run as assertions too (invariant 9) |
| Gate | `gate.ps1`: black, flake8, ruff, then `pytest tests`, every step on `venv\Scripts\python.exe` |
| Coverage | 100% branch over `stellody.domain` and `stellody.application` |
| Build | Nuitka below 4.3 on Windows (`buildexe.py`, `buildinstaller.py`) and macOS (`builddmg.py`); Flatpak (`build_flatpak.sh`) |
| Layers | `UI -> Application -> Domain <- Infrastructure` under `stellody/`, one composition root (`stellody/composition.py`) |

Radio code follows the same layers rather than the plan's `radio/` tree: the
directory, stream and store rules in `domain`, their use cases and ports in
`application`, the HTTP, FFmpeg and SQLite adapters in `infrastructure`, the
views in `ui`.

## 2. The audio pipeline

One feeder thread per loaded source (`WasapiPlayback._feed` in
`infrastructure/audio.py`) does this per block of `BLOCK_FRAMES`:

1. `session.reader.read` returns PCM from an `AudioSource` (`decode.py`):
   `SourceReader` for what libsndfile opens, `PacketReader`
   (`packet_decode.py`) for `PACKET_SUFFIXES`. `open_source` chooses by suffix.
2. `filtering.process` applies the equalizer (`infrastructure/filtering.py`),
   designed per sample rate; a flat curve hands the block back untouched.
3. `_scaled` applies the volume in software; mute is the volume at
   `SILENT_VOLUME` (`application/sound_settings.py` hands the player
   `Loudness.audible`). At `UNITY_VOLUME` the block is untouched.
4. `session.fitted` spreads mono across the stream's channels.
5. `session.stream.write` blocks until the device has room (the pacing).
6. `Meter.measure` feeds the visualiser from the equalised block, after the
   write and before the volume (`metering.py`, `analysing.py`).

The plan's order (EQ, volume, tap) differs only at step 6: the tap reads the
equalised block, so the visualiser ignores the volume.

The device and its mode: `_opener` (`output_list.open_named`) opens the stream
on the chosen device for an `OutputRequest` of rate, depth and mode;
`output.py` picks WASAPI exclusive, Core Audio or the PortAudio substrate.

Three facts that decide how a stream source joins this chain:

- **The device is opened before the source.** `Transport._load_current` builds
  the `OutputRequest` from the probed `Track` (rate, depth), then `load` opens
  the stream, then the reader. A station's rate is known only after
  connecting, so radio has to connect first, then ask for the stream.
- **`read` runs under `session.lock`**, which `position()` and `seek` also
  take; the interface's poll asks `position()`. A read that waits on the
  network under that lock stalls the window. A stream source must read from
  its own buffer, filled by a separate network thread, never block there.
- **`PacketReader` cannot play a live stream as it is.** `_slice_frames` takes
  the length from `stream.duration`, which a live stream does not state
  (measured below), so `frame_count` is nought and the first `read` ends the
  track. `seek` also reopens the container, which a live stream cannot do.

Everything from step 2 onward is reachable unchanged by any reader satisfying
`AudioSource`, so the plan's audio-path rule is met by a new reader plus a new
way to open the session; nothing bypasses the chain.

## 3. Can the decoder take network streams?

Measured on the venv (PyAV 18.1.0, libavformat 62.12) against a loopback HTTP
server on 127.0.0.1, so no internet was involved. Each case is reproducible by
serving the named shape from `http.server` and opening it with `av.open`.

| Case | Result |
|---|---|
| HTTP MP3, Icecast style | **Yes.** Opens and decodes the whole stream |
| End of a stream with no `Content-Length` | Ends in `av.error.OSError` errno 5 after the last frame. A drop and an end look alike |
| `stream.duration` of a live HTTP stream | `None` (with `Content-Length` it is stated) |
| ICY headers (`icy-name`, `icy-genre`) | **Yes**, in `container.metadata` at open |
| ICY `StreamTitle` at open | **Yes**, in `container.metadata` |
| ICY `StreamTitle` changing mid-stream | **No.** A title changed partway never reached `container.metadata` |
| HLS (`.m3u8` plus `.ts` segments, AAC) | **Yes**, through FFmpeg's `hls` demuxer |
| HLS ID3 timed metadata | Not measured |
| MP3, AAC (ADTS), FLAC, Ogg Opus from a non-seekable file-like object | **Yes**, all decode through `av.open(fileobj, format=...)` |
| Ogg Vorbis | Decoder present; not measured (the build has no Vorbis encoder to make a fixture) |
| HTTPS | Likely. `https://` against a plain server fails with `UnknownError` (a handshake), not `ProtocolNotFoundError` as an unknown scheme does. Not proved by a real TLS fetch |
| What FFmpeg sends | `User-Agent: Lavf/<version>` and `Icy-MetaData: 1` on every request, HLS included |
| macOS and Linux builds | Not measured; each wheel carries its own FFmpeg |

What follows for Phase 2 (a proposal, not yet built): Stellody owns the HTTP
connection for Icecast and Shoutcast streams, sends its own user agent,
parses `icy-metaint` blocks itself (which is the only way to see a title
change) and hands the audio bytes to PyAV as a file-like object. HLS is opened
by FFmpeg with its `user_agent` option set. Either way a network thread fills a
buffer and the reader drains it.

## 4. The interface

**Top tray** (`ui/toolbar.py`, `LibraryTray`), laid out by
`tray_parts.centred_row`: Choose music folder, Filter, Search (the box opens
beside it) on the left; Previous, Play/Pause, Stop, Next centred; the
discovery bars, Discover, Unanswered artists, a rule, the appearance toggle
and Help on the right.

**There is no Stellody icon in the window.** The application icon is set with
`setWindowIcon` (`ui/main_window.py`), so the system draws it in the title bar;
on Windows a click there opens the system menu.

**Bottom strip** (`ui/bottom_tray.py`, `BottomTray`): Donate, a rule, Rescan,
Repair, a rule, the List/Album art toggle and the art size button
(`ui/showing_controls.py`), a rule, the visualiser style button; the visualiser
centred; then volume, mute, a rule, output device, exclusive output, the
equalizer (`ui/sound_controls.py`), a rule, shuffle and repeat.

**Art size** is one button cycling `CoverSize` (`ui/covering.py`): medium,
large, extra large, stored by name under `SETTING_COVER_SIZE`.

**Menus** (`ui/menus.py`, `ui/menu_mirrors.py`): File, Edit, View, Sound,
Control, Help. View holds Light and Dark appearance, Album art and List, Album
art size, Visualiser style, Go to playing album, Sort Z to A, Expand all and
Collapse all. Every picture button bar the volume slider and donate is mirrored
on the menu bar (Oliver's ruling); `tests/ui/test_menu_sweep.py` asserts it.

**Keys in use:** Ctrl+J (Go to playing album) is the only window shortcut.
Space chooses a row exactly as Enter does (`ui/activating.py`) and presses a
menu item (`ui/menu_bar.py`). Ctrl+1, Ctrl+2 and Ctrl+D are unused. There is no
search shortcut and no stop shortcut.

**Now playing:** `ui/now_playing.py` writes the label along the foot;
`ui/playing_mark.py` marks the playing track in the model.

## 5. Settings and persistence

- Stellody's directory: `data_dir()` in `infrastructure/paths.py`
  (`%LOCALAPPDATA%\Stellody`, `~/Library/Application Support/Stellody`,
  `$XDG_DATA_HOME/stellody`).
- Settings: a `settings` key and value table in the library database
  (`infrastructure/store.py`); keys named once in `ui/settings_keys.py`.
- Schema: `PRAGMA user_version`, raised by numbered idempotent steps in
  `infrastructure/database_schema.py`; every step runs on every open.
- Backups (`BACKUP.md`) record each file's schema range; a new store joins
  them or is named as left out.
- Writing to disk is allowed only in the modules listed by
  `tests/structural/test_readonly.py` (invariant 2).

## 6. Theming

`ui/palette.py` is the only module holding a colour value: one `Palette` per
`Mode` (light, dark), named by role. `ui/theme.py` builds the stylesheet from
it. Radio fallback tiles take their colours from these tokens.

## 7. The guide

`ui/guide.py` builds one page from sections (`_top_tray_html`,
`_bottom_tray_html` and others); `guide_discovery.py` and `guide_backups.py`
hold whole topics. `tests/ui/test_guide.py` sweeps every icon getter, so a new
button with no guide entry fails the suite.

## 8. The website

The site is `docs/` in this repository, served as stellody.co.uk
(`docs/CNAME`); pushing `main` publishes it (`DEVELOPMENT.md`). Nothing in this
repository mirrors it elsewhere. `stamp_version.py` stamps `docs/`.

## 9. Where the plan meets a settled rule

Each item is settled unless it says it is open.

1. **Streaming leaves Not planned** in `PLAN.md`; Radio mode is open work
   there (Oliver's ruling).
2. **Invariant 12 is amended** (Oliver's ruling): it names two more modules,
   the Radio Browser client and the station stream reader; the playback path
   reaches the network only through that reader. Changed in Phase 1, with the
   modules it permits.
3. **Hosts** (Oliver's ruling): the Radio Browser client is held to
   `*.api.radio-browser.info`. A station stream may reach any host over http
   or https only; a redirect is followed only to http or https; only a URL
   from the directory, a favourite or a station the listener added is opened.
4. **PyAV joins the offline guard** (Oliver's ruling): `NETWORK_LIBRARIES` in
   `tests/structural/test_offline.py` omits `av`, while `av.open(url)` was
   measured reaching a server. Added in Phase 2 with the stream reader, so a
   URL reaches PyAV only there; Phase 1 opens nothing through PyAV.
5. **Invariant 17** builds the discovery user agent from the name, the version
   and one fixed contact address; the plan's user agent fits that shape.
6. **A separate `radio.db`** needs a writer in invariant 2's list and a place
   in backups; the alternative is new tables in the library database through
   `database_schema.py`. Open (Phase 3).
7. **No exclusive output in Radio mode** (Oliver's ruling): its button, its
   Sound menu entry and its guide text are hidden there. Player mode keeps
   exclusive output as it is (`follow_song` in `ui/switches.py`).
8. **The way back to Player mode is `assets/application-icon.png`** (Oliver's
   ruling), a tray button rather than the title bar's icon. No getter names
   that file yet; `application_icon_path` resolves `stellody.ico` for the
   taskbar. It shows in Radio mode only (Oliver's ruling).
9. **Space does not choose a row in Radio mode** (Oliver's ruling); in Player
   mode it chooses one exactly as Enter does (`ui/activating.py`). Open
   (Phase 5): whether Space plays and pauses there, as the plan proposes.
10. **Station logos take Player mode's art sizes** (Oliver's ruling): the same
    `CoverSize` choices on the same cycling button.
11. **Hidden in Radio mode** (Oliver's ruling): Search, Rescan, Repair and the
    List/Album art toggle; the discovery group in the top tray (its bars,
    Discover and Unanswered artists). **Shown:** the visualiser style button.
12. **Filter stays in Radio mode; what it narrows is undefined** (Oliver's
    ruling). Open (Phase 5): a candidate is the plan's station filters
    (country, language, genre, codec, minimum bitrate) behind this button
    instead of a row above the grid; it is settled with the radio view, not
    assumed.
13. **Coverage:** the plan asks for 85% on radio code outside the interface;
    the existing gate already holds domain and application at 100% branch,
    which radio code there inherits.

## 10. Baseline

`gate.ps1` is green before any radio code: black, flake8 and ruff clean, the
whole suite passing with one test skipped, domain and application at 100%
branch coverage. Every later phase is held to that.

## 11. The directory client

Requirements for asking the Radio Browser directory. EARS form; each names its
test. The directory is `RadioDirectory` (`application/radio_directory.py`); it
asks through the `DirectoryTransport` and `MirrorRecords` ports
(`application/radio_ports.py`), which `infrastructure/radio_browser.py`
satisfies. Constants named here live in `domain/radio.py` unless said.

**FR-R1 Mirrors from the service record**
- Requirement: When the directory needs a server and holds no current list,
  the directory shall ask the `MIRROR_SERVICE` record and keep each target
  inside `MIRROR_FAMILY`.
- Verified by: `tests/application/test_radio_directory.py::TestFindingMirrors::test_the_service_record_names_the_mirrors`

**FR-R2 The server list when the record fails**
- Requirement: If the service record answers no target inside
  `MIRROR_FAMILY`, then the directory shall read the mirrors from
  `SERVERS_PATH` on `ALL_MIRRORS_HOST`.
- Verified by: `tests/application/test_radio_directory.py::TestFindingMirrors::test_a_silent_record_falls_back_to_the_server_list`

**FR-R3 The built-in mirrors when both fail**
- Requirement: If neither the record nor the server list names a mirror, then
  the directory shall use `FALLBACK_MIRRORS`.
- Verified by: `tests/application/test_radio_directory.py::TestFindingMirrors::test_both_failing_falls_back_to_the_built_in_mirrors`

**FR-R4 Mirrors in a random order**
- Requirement: The directory shall try the mirrors in the order its injected
  shuffle gives them.
- Verified by: `tests/application/test_radio_directory.py::TestFindingMirrors::test_the_mirrors_are_tried_in_the_shuffled_order`

**FR-R5 Failing over**
- Requirement: If a request to a mirror fails, then the directory shall ask
  the next mirror; it shall keep asking the mirror that answered.
- Verified by: `tests/application/test_radio_directory.py::TestFailingOver`

**FR-R6 No mirror answering**
- Requirement: If every mirror fails a request, then the directory shall raise
  `DirectoryUnreachableError` and find the mirrors again at the next request.
- Verified by: `tests/application/test_radio_directory.py::TestFailingOver::test_every_mirror_failing_is_unreachable`, `tests/application/test_radio_directory.py::TestFailingOver::test_every_mirror_failing_sends_the_next_ask_to_find_them_again`

**FR-R7 The mirror list is kept for a day**
- Requirement: The directory shall keep a mirror list for `MIRROR_LIST_KEEP_S`
  from when it was found, then find it again.
- Verified by: `tests/application/test_radio_directory.py::TestFindingMirrors::test_the_list_is_found_again_after_a_day`

**FR-R8 Who is asking**
- Requirement: The transport shall send `USER_AGENT` from
  `infrastructure/courtesy.py` with every request; no other user agent.
- Verified by: `tests/infrastructure/test_radio_browser.py::test_every_request_names_stellody`, `tests/structural/test_user_agent.py::test_the_radio_client_sends_that_agent_and_no_other`

**FR-R9 Searching**
- Requirement: When a search is asked, the directory shall request
  `SEARCH_PATH` with the query's name, country code, language, tags, codec,
  minimum bitrate, order, direction, `PAGE_SIZE` and offset, hiding broken
  stations unless the query says otherwise.
- Verified by: `tests/domain/test_radio.py::TestTheQuery`, `tests/application/test_radio_directory.py::TestSearching`

**FR-R10 Reading a station**
- Requirement: The directory shall take a station's stream address from
  `url_resolved`, else `url`; it shall drop an entry with no uuid, no name or
  no http or https address.
- Verified by: `tests/domain/test_radio.py::TestReadingAStation`

**FR-R11 A search answered once in ten minutes**
- Requirement: While an identical search was answered within
  `SEARCH_KEEP_S`, the directory shall answer it from memory.
- Verified by: `tests/application/test_radio_directory.py::TestSearching::test_a_repeated_search_is_answered_from_memory`

**FR-R12 Facets**
- Requirement: When the countries, languages, tags or codecs are asked, the
  directory shall request that list once per `FACET_KEEP_S`.
- Verified by: `tests/domain/test_radio.py::TestFacets`, `tests/application/test_radio_directory.py::TestFacets`

**FR-R13 Counting a play**
- Requirement: When a play is counted, the directory shall request
  `CLICK_PATH` for that station once; if no mirror answers, then it shall
  report False rather than raise.
- Verified by: `tests/application/test_radio_directory.py::TestCountingAndVoting`

**FR-R14 Voting**
- Requirement: When a vote is cast, the directory shall answer with whether
  the directory accepted it and the directory's own message.
- Verified by: `tests/domain/test_radio.py::TestVoting`, `tests/application/test_radio_directory.py::TestCountingAndVoting`

**FR-R15 A station identity is checked first**
- Requirement: If a station identity is not in UUID form, then the directory
  shall refuse it before any request.
- Verified by: `tests/application/test_radio_directory.py::TestCountingAndVoting::test_a_malformed_identity_is_refused_unasked`

**FR-R16 Where the client may go**
- Requirement: The transport shall request only https addresses inside
  `MIRROR_FAMILY`; it shall refuse any other address and any redirect leaving
  it.
- Verified by: `tests/infrastructure/test_radio_browser.py::TestWhereItMayGo`

**NFR-R-PRIV-001 What a request carries.** Only what the listener asked: the
search terms, the facet kind or a station's identity, plus the user agent.
Nothing about the library or the machine.

The directory never asks on a timer; it asks only when called.
`tools/radio_search.py` asks the live directory by hand and is never run by
the suite; `--check-fallbacks` asks each of `FALLBACK_MIRRORS` in turn.

Measured with it: the service record and the server list each name one
mirror, `de1`. The plan's other built-in mirrors, `nl1` and `at1`, no longer
resolve, so `FALLBACK_MIRRORS` holds `de1` alone (Oliver's ruling). The service record was read on the main thread under a
`QCoreApplication`; a lookup from a worker thread inside the application is
not yet measured (Phase 5).
