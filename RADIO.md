# Radio mode

Radio mode's specification: the codebase notes it was built on (sections 1 to
8), the rulings (section 9) and the requirements, each naming its test
(sections 11 to 17). Where this file and the code disagree, the code wins. An
item in section 9 is changed only once Oliver has ruled on it.

## 1. Stack

| Concern | What the repository uses |
|---|---|
| Language | Python, `requires-python = ">=3.13"` (`pyproject.toml`); the venv runs 3.13 |
| Interface | PySide6 widgets; no QML. Pinned in `requirements.txt` |
| Audio | soundfile (libsndfile) and PyAV (FFmpeg) to decode; sounddevice (PortAudio) to play; numpy between them |
| Tags | mutagen |
| Storage | SQLite through `sqlite3`; JSON files for discovery and shops |
| Network | `PySide6.QtNetwork` (`fetching.py`, the DNS record in `radio_browser.py`, the single-instance channel in `instance.py`), `urllib` (`cover_search.py`, `update_source.py`, `radio_browser.py`, `station_stream.py`) |
| Tests | pytest, pytest-cov, pytest-qt; no mocking library, Qt never mocked (`TESTING.md`) |
| Style | black (88, py313), flake8 (`setup.cfg`), ruff; all three run as assertions too (invariant 9) |
| Gate | `gate.ps1`: black, flake8, ruff, then `pytest tests`, every step on `venv\Scripts\python.exe` |
| Coverage | 100% branch over `stellody.domain` and `stellody.application` |
| Build | Nuitka below 4.3 on Windows (`buildexe.py`, `buildinstaller.py`) and macOS (`builddmg.py`); Flatpak (`build_flatpak.sh`) |
| Layers | `UI -> Application -> Domain <- Infrastructure` under `stellody/`, one composition root in two modules (`stellody/composition.py`, `stellody/launch.py`) |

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

Measured on the venv's PyAV against a loopback HTTP server on 127.0.0.1, so
no internet was involved. Each case is reproducible by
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

So Stellody owns the HTTP connection for Icecast and Shoutcast streams
(`infrastructure/station_stream.py`): it sends its own user agent, parses
`icy-metaint` blocks itself (the only way to see a title change) and hands
the audio bytes to PyAV as a file-like object. HLS is opened by FFmpeg with its
`user_agent` option set. Either way a network thread fills a buffer and the
reader drains it (`infrastructure/live_reader.py`).

## 4. The interface

**Top tray** (`ui/toolbar.py`, `LibraryTray`), laid out by
`tray_parts.centred_row`: the mode buttons (section 14), Filter, Search (the
box opens beside it) on the left; Previous, Play/Pause, Stop, Next centred; the
discovery bars, Discover, Unanswered artists, a rule, the appearance toggle
and Help on the right.

**The application icon** is set with `setWindowIcon` (`ui/main_window.py`), so
the system draws it in the title bar; on Windows a click there opens the
system menu. Inside the window it appears only as Radio mode's way back.

**Bottom strip** (`ui/bottom_tray.py`, `BottomTray`): Donate, Choose music
folder (item 40), a rule, Rescan, Repair, a rule, the List/Album art toggle and the art size button
(`ui/showing_controls.py`), a rule, the visualiser style button; the visualiser
centred; then volume, mute, a rule, output device, exclusive output, the
equalizer (`ui/sound_controls.py`), a rule, shuffle and repeat.

**Art size** is one button cycling `CoverSize` (`ui/covering.py`): medium,
large, extra large, stored by name under `SETTING_COVER_SIZE`.

**Menus** (`ui/menus.py`, `ui/menu_mirrors.py`): File, Edit, View, Sound,
Control, Help. View holds the mode entries (FR-R43), Light and Dark
appearance, Album art and List, Album art size, Visualiser style, Go to playing
album (Go to playing station in Radio mode), Sort Z to A, Expand all and
Collapse all. Every picture button bar the volume slider and donate is mirrored
on the menu bar (Oliver's ruling); `tests/ui/test_menu_sweep.py` asserts it.

**Keys in use:** Ctrl+J (Go to playing album; Go to playing station in Radio
mode) is the only menu shortcut;
Escape shrinks a picture filling the window (`ui/picturing.py`). In Player
mode Space chooses a row exactly as Enter does (`ui/activating.py`; Radio
mode, item 10) and presses a menu item (`ui/menu_bar.py`). Ctrl+1, Ctrl+2 and Ctrl+D are unused. There is no
search shortcut and no stop shortcut.

**Now playing:** `ui/now_playing.py` writes the label along the foot;
`ui/playing_mark.py` marks the playing track in the model. In Radio mode
`ui/radio_listening.py` shows the station playing in place of the grid
(section 18).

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
`_bottom_tray_html` and others); `guide_radio.py`, `guide_discovery.py` and
`guide_backups.py` hold whole topics. `tests/ui/test_guide.py` sweeps every icon getter, so a new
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
   A station's logo is fetched by the same module under the same rule
   (Oliver's ruling), as is the homepage read for one where the favicon gives
   nothing (item 50), so invariant 12 stays at six.
4. **PyAV joins the offline guard** (Oliver's ruling): `NETWORK_LIBRARIES` in
   `tests/structural/test_offline.py` omits `av`, while `av.open(url)` was
   measured reaching a server. `AV_PERMITTED` in that test names the three
   modules that may import PyAV; only `station_stream.py` hands it an address.
5. **No pause in Radio mode** (Oliver's ruling): Play and Stop only; Play
   always joins the broadcast live.
6. **Invariant 17** builds the discovery user agent from the name, the version
   and one fixed contact address; the plan's user agent fits that shape.
7. **Radio data is tables in the library database** (Oliver's ruling), added
   by a numbered step in `database_schema.py`; no separate `radio.db`.
8. **No exclusive output in Radio mode** (Oliver's ruling): its button and its
   Sound menu entry are hidden there; the guide's Radio mode section says it
   is absent. Player mode keeps
   exclusive output as it is (`follow_song` in `ui/switches.py`).
9. **The way back to Player mode is `assets/application-icon.png`** (Oliver's
   ruling), a tray button rather than the title bar's icon, resolved by
   `player_mode_icon_path`; `application_icon_path` resolves `stellody.ico`
   for the taskbar. It shows in Radio mode only (Oliver's ruling).
10. **Space does not choose a row in Radio mode** (Oliver's ruling); in Player
   mode it chooses one exactly as Enter does (`ui/activating.py`). In Radio
   mode Space plays the station in hand and stops it while it plays
   (Oliver's ruling).
11. **Station logos take Player mode's art sizes** (Oliver's ruling): the same
    `CoverSize` choices on the same cycling button.
12. **Hidden in Radio mode** (Oliver's ruling): Search, Rescan, Repair and the
    List/Album art toggle; the discovery group in the top tray (its bars,
    Discover and Unanswered artists). **Shown:** the visualiser style button.
13. **Filter stays in Radio mode and narrows the stations** (Oliver's
    ruling) by language, genre, codec and minimum bitrate, behind the Filter
    button rather than a row above the grid. Country is not among them: the
    flags choose it (item 14).
14. **Countries by flag** (Oliver's ruling, Phases 4 and 5). In Radio mode
    a button showing `assets/flags/world.png` sits in the top tray directly
    right of the application icon button. Pressing it shows the flags in
    `assets/flags/` in the main area, each with its country's name beneath,
    sized by the art size choice. Pressing a flag shows that country's
    stations; the world tile there shows every country. The tray button alone
    wears the cross while the flags are shown, drawn by `struck_through` as
    mute's is; it shows what a press would do. Each flag's name and country
    code come from a table, not its file name: two file names are misspelt
    (`phillipines.png`, `south-africe.png`). The flags replace a country
    filter (Oliver's ruling): what the Filter button narrows (item 13) leaves
    country out.
15. **Coverage:** the plan asks for 85% on radio code outside the interface;
    the existing gate already holds domain and application at 100% branch,
    which radio code there inherits.
16. **Switching mode stops the other mode's audio** (Oliver's ruling): one
    audio chain plays one source at a time.
17. **Stellody always opens in Player mode** (Oliver's ruling); the mode is
    not saved between runs.
18. **Favourites and recently played sit in a sidebar; there are no chips**
    (Oliver's ruling). The flag grid chooses a country; its stations fill the
    main area as Player mode's grid does. Favourites follow Safari's model
    (Oliver's ruling): each shown as its logo and name; reordered by dragging;
    renamed and removed from a right-click menu.
19. **The radio-mode button and the way back share one place** (Oliver's
    ruling): the far left of the top tray, so the modes toggle without the
    pointer moving (Choose music folder is hidden in Radio mode, so any
    other place shifts between modes); `radio-mode.png` in
    Player mode and `application-icon.png` in Radio mode; the world button
    sits directly right of that place.
20. **Choose music folder is hidden in Radio mode** (Oliver's ruling).
21. **Previous and Next are hidden in Radio mode** (Oliver's ruling); its
    transport is Play and Stop.
22. **Phase 4 ends with the flag grid** (Oliver's ruling): mode switching, the
    tray buttons, the hiding and the flags shown and hidden by the world
    button. A flag listing its country's stations is Phase 5.
23. **The flags ship at the size album artwork is kept at** (Oliver's
    ruling): `THUMBNAIL_PX` in `infrastructure/artwork.py`, read by
    `art_edge_px()`.
24. **Phase 5 is stations, now playing, the sidebar and the filter**
    (Oliver's ruling), built in that order: a country's stations, played
    through the chain with what they send named along the foot; then the
    favourites and recent sidebar; then Filter.
25. **A country's stations arrive as the grid is scrolled** (Oliver's
    ruling): `PAGE_SIZE` at a time, the next page asked for at the end of the
    grid.
26. **The sidebar sits on the left** (Oliver's ruling), as Safari's does.
27. **The sidebar is always shown in Radio mode** (Oliver's ruling): beside
    the flags, the stations and the station playing alike, with nothing to
    show or hide it.
28. **A station becomes a favourite from its right-click menu or by being
    dragged onto the favourites** (Oliver's ruling).
29. **The sidebar holds two sections** (Oliver's ruling): Favourites above,
    Recently played beneath, at most `RECENT_LIMIT` of them.
30. **Filter's genres are the directory's most used tags** (Oliver's ruling),
    biggest first, as the directory has them: they mix genres with places and
    words such as "music", which are left in.
31. **A filter asks for one genre at most** (Oliver's ruling).
32. **The minimum bitrate is chosen from steps** (Oliver's ruling): any, 64,
    128, 192, 256 or 320 kbps (`BITRATE_STEPS`).
33. **A filter lasts until it is cleared** (Oliver's ruling): it narrows every
    country chosen while it is on and is not saved between runs.
34. **A discovery search running is stopped before Radio mode, if the
    listener agrees** (Oliver's ruling). Radio mode hides discovery's bars and
    its stop, so a run is never left going out of sight.
35. **A station played is counted with the directory** (Oliver's ruling):
    its identity goes to Radio Browser's click count (FR-R13), said plainly
    wherever Stellody says what leaves the machine.
36. **A station follows the output device as a track does** (Oliver's
    ruling): moved by connecting again, the same listen, not a second play.
37. **The globe waits for a country** (Oliver's ruling): the world button and
    View > Countries are disabled in Radio mode until a country has been
    chosen, since putting the flags away before then shows nothing. While a
    station's view is shown they are offered, since the flags and the view are
    then both somewhere to go (FR-R79).
38. **A hovered flag or station wears the green ring** (Oliver's ruling), the
    ring a hovered control wears; a single click on a flag chooses it. The
    station in hand keeps the ring once the pointer leaves, in the grid or the
    sidebar, so Play at the top plainly starts that one. One station wears it
    at a time: choosing in one place lets go the others.
39. **Every station's right-click menu leads with Play or Stop** (Oliver's
    ruling): Stop for the station connecting or playing, Play for any other.
40. **Choose music folder moves to the bottom strip** (Oliver's ruling),
    directly right of Donate: it is used about once, so it gives the top
    tray's far left to the mode button (item 19).
41. **Radio mode resets the waveform** (Oliver's ruling): the position bar
    draws a flat line from the moment Radio mode opens, never the shape of
    the track highlighted or just stopped in the library. The library's play
    count beside it goes too, since it follows the same highlight.
42. **The flags ship as lossless WebP** (Oliver's ruling): the same pixels as
    the PNG masters at the art size, in about three quarters of the bytes
    (5,914 KB to 4,521 KB, measured). The masters in `assets/flags/` stay PNG.
43. **A station that keeps failing is marked, never hidden** (Oliver's
    ruling): every start and every failed start is reported to the radio
    library; a station marked possibly offline wears a quiet mark where it is
    shown.
44. **The listener's own stations and M3U are offered** (Oliver's ruling): a
    station added by address joins the favourites; favourites are exported
    and imported as M3U from the favourites menu and the File menu.
45. **No votes are sent** (Oliver's ruling): voting is removed; the play
    count (item 35) is the one thing a play tells the directory.
46. **Filter names start with a capital** (Oliver's ruling): the directory's
    lower-case names are shown with the first letter raised (`capitalised`),
    in the dialog and wherever a filter is worded; the search still sends the
    directory's own spelling.
47. **A station shows how long it has been heard, not a position**
    (Oliver's ruling): a live stream has no length, so the position bar
    carries no marker and no seeking in Radio mode; its clock counts the time
    listened.
48. **The station playing fills the area** (Oliver's ruling): while a station
    plays, its logo and details replace the flags or the stations; the globe
    goes back to the flags, Stop to what was shown before.
49. **The station view says everything known** (Oliver's ruling): what is
    playing, where from and in what language, the genres, the codec and
    bitrate; the homepage, as a link.
50. **A station's homepage is the second source of its logo** (Oliver's
    ruling): where the directory's favicon is missing or not worth showing,
    the homepage is read for the pictures it names, icons before `og:image`.
    Measured on the hundred most played stations: the favicon left 28 (United
    Kingdom) and 40 (United States) as initials tiles; their homepages gave a
    usable picture for 23 and 22. Logo services run by others were not taken:
    each would be sent every station's address.

## 10. Baseline

Every phase is held to `gate.ps1` green (section 1): black, flake8 and ruff
clean, the whole suite passing, domain and application at 100% branch
coverage.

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
  directory shall request that list once per `FACET_KEEP_S`, biggest first by
  station count and at most `FACET_LIMIT` long. Asked plainly, the tag list
  comes back alphabetical and cut off at "air", without "pop", "rock" or
  "jazz".
- Verified by: `tests/domain/test_radio.py::TestFacets`, `tests/application/test_radio_directory.py::TestFacets`

**FR-R13 Counting a play**
- Requirement: When a play is counted, the directory shall request
  `CLICK_PATH` for that station once; if no mirror answers, then it shall
  report False rather than raise.
- Verified by: `tests/application/test_radio_directory.py::TestCounting`, `tests/domain/test_radio.py::TestDirectoryAnswer`

**FR-R14 No votes**
- Requirement: The directory client shall offer no way to vote for a station
  (item 45).
- Verified by: `tests/application/test_radio_directory.py::TestCounting::test_the_directory_offers_no_way_to_vote`

**FR-R15 A station identity is checked first**
- Requirement: If a station identity is not in UUID form, then the directory
  shall refuse it before any request.
- Verified by: `tests/application/test_radio_directory.py::TestCounting::test_a_malformed_identity_is_refused_unasked`

**FR-R16 Where the client may go**
- Requirement: The transport shall request only https addresses inside
  `MIRROR_FAMILY`; it shall refuse any other address and any redirect leaving
  it.
- Verified by: `tests/infrastructure/test_radio_browser.py::TestWhereItMayGo`

**NFR-R-PRIV-001 What a request carries.** Only what the listener asked: the
search terms, the facet kind or a station's identity, plus the user agent and
an `Accept` header naming JSON. Nothing about the library or the machine.

The directory never asks on a timer; it asks only when called.
`tools/radio_search.py` asks the live directory by hand and is never run by
the suite; `--check-fallbacks` asks each of `FALLBACK_MIRRORS` in turn.

The service record and the server list each name one mirror, `de1`; the
plan's other built-in mirrors, `nl1` and `at1`, do not resolve, so
`FALLBACK_MIRRORS` holds `de1` alone (Oliver's ruling). The
service record was read on the main thread under a `QCoreApplication`; a
lookup from a worker thread inside the running application is not measured.

## 12. Playing a station

Requirements for playing a station's stream through the existing chain. The
use case is `RadioPlayer` (`application/radio_playing.py`); the stream is
opened by `infrastructure/station_stream.py` (one of invariant 12's six),
buffered by `infrastructure/live_reader.py` and fed by the engine's own feeder
(`WasapiPlayback.load_live`). Constants named here live in
`domain/streaming.py` unless said.

**FR-R17 Playlist wrappers**
- Requirement: When a station's address answers with a PLS or M3U playlist
  holding no `#EXT-X-` line, the stream opener shall try each http or https
  entry in order until one plays.
- Verified by: `tests/domain/test_streaming.py::TestPlaylists`, `tests/infrastructure/test_station_stream.py::TestResolving`

**FR-R18 HLS**
- Requirement: When a station's address answers with a playlist holding an
  `#EXT-X-` line, the stream opener shall hand that address to FFmpeg's HLS
  demuxer with `USER_AGENT`.
- Verified by: `tests/domain/test_streaming.py::TestPlaylists::test_a_playlist_with_media_tags_is_hls`, `tests/infrastructure/test_station_stream.py::TestResolving::test_hls_is_decoded`

**FR-R28 Redirects**
- Requirement: If a station's address redirects to a scheme other than http or
  https, then the stream opener shall refuse it (Oliver's ruling).
- Verified by: `tests/infrastructure/test_station_stream.py::TestResolving::test_a_redirect_to_another_scheme_is_refused`

**FR-R19 Starting**
- Requirement: When a station is played, the radio player shall report
  `StreamState.CONNECTING` until `PREBUFFER_S` of sound is decoded; if that
  takes longer than `STARTUP_TIMEOUT_S`, then it shall raise
  `StationUnavailableError`.
- Verified by: `tests/infrastructure/test_live_reader.py::TestStarting`, `tests/application/test_radio_playing.py`

**FR-R20 Reconnecting**
- Requirement: If a playing stream drops, then the live reader shall report
  `StreamState.RECONNECTING` and connect again after each delay in
  `RECONNECT_DELAYS_S`, then every `RECONNECT_STEADY_S`, until
  `RECONNECT_GIVE_UP_S` has passed since the drop.
- Verified by: `tests/domain/test_streaming.py::TestReconnecting`, `tests/infrastructure/test_live_reader.py::TestReconnecting`

**FR-R21 Giving up**
- Requirement: If no connection succeeds within `RECONNECT_GIVE_UP_S`, then
  the live reader shall report `StreamState.FAILED` and end the stream.
- Verified by: `tests/infrastructure/test_live_reader.py::TestReconnecting::test_it_gives_up_after_the_limit`

**FR-R22 Stopping ends every attempt**
- Requirement: When playback stops, the live reader shall end its connection
  and every pending reconnection.
- Verified by: `tests/infrastructure/test_live_reader.py::TestStopping`

**FR-R23 Titles**
- Requirement: While a stream carries ICY metadata, the stream opener shall
  report each `StreamTitle`, trimmed and with runs of spaces collapsed, split
  into artist and title at the first `TITLE_SEPARATOR`.
- Verified by: `tests/domain/test_streaming.py::TestTitles`, `tests/infrastructure/test_station_stream.py::TestTitles`

**FR-R24 The same chain as the library**
- Requirement: The engine shall feed a station's sound through the equalizer,
  the volume, the visualiser's meter and the chosen device exactly as it feeds
  a track, in shared mode only (Oliver's ruling).
- Verified by: `tests/infrastructure/test_live_playback.py`

**FR-R25 A starved stream never holds the window**
- Requirement: While the live reader holds less sound than a block, it shall
  hand back what it holds padded with silence, without waiting.
- Verified by: `tests/infrastructure/test_live_reader.py::TestReading`

**FR-R26 Play and Stop only**
- Requirement: The radio player shall offer play and stop; it shall offer no
  pause, so play always joins the broadcast live (Oliver's ruling).
- Verified by: `tests/application/test_radio_playing.py`

**FR-R27 More than two channels**
- Requirement: If a station decodes to more than two channels, then the radio
  player shall refuse it with `StationUnavailableError`.
- Verified by: `tests/application/test_radio_playing.py::test_more_than_two_channels_is_refused`

**NFR-R-PRIV-002 What a station is sent.** The request for its address, the
user agent and `Icy-MetaData: 1`. Nothing else.

**Only the station's own thread closes its stream.** `LiveReader.close` asks
the stream to end (`interrupt`); freeing the decoder from another thread mid
decode ends the process with exit code 3. Held by
`tests/infrastructure/test_live_reader.py::TestStopping::test_closing_ends_the_connection_and_the_thread`.

**By hand on a real device:** `tools/radio_play.py` plays a live station
through the chain; whether the equalizer and volume changes are heard is for a
listener (`--eq-test`, `--volume-test`). HLS is decoded only on loopback.

**Known limit.** A Shoutcast server answering with an `ICY 200 OK` status line
rather than HTTP is refused by Python's HTTP client; how many stations do so
is not measured.

## 13. Keeping stations

Requirements for what Radio mode remembers. The tables live in the library
database (Oliver's ruling), created by schema step 2
(`infrastructure/radio_rows.py`, through `database_schema.py`); nothing touches
a music file. The use case is `RadioLibrary` (`application/radio_library.py`)
over the `RadioStore` port; rules live in `domain/radio_library.py`.

**FR-R30 Favourites play offline**
- Requirement: When a station is made a favourite, the radio library shall keep
  everything needed to play it (name, both addresses, logo address) so it plays
  with the directory unreachable.
- Verified by: `tests/infrastructure/test_radio_store.py::TestFavourites`

**FR-R31 Favourites keep their order and a chosen name**
- Requirement: The radio library shall list favourites in the order the
  listener set; a renamed favourite shall show its chosen name.
- Verified by: `tests/application/test_keeping_stations.py::TestFavourites`

**FR-R32 Recently played**
- Requirement: When a station has played, the radio library shall record when
  and for how long; the recent list shall hold each station once, newest first,
  at most `RECENT_LIMIT` of them.
- Verified by: `tests/application/test_keeping_stations.py::TestHistory`

**FR-R33 The listener's own stations**
- Requirement: When the listener adds a station by address (the favourites'
  menu or the File menu, Radio mode only), the radio library shall keep it
  under an identity outside the directory's form, so it is never counted or
  sent to the directory. It shall join the favourites; letting the
  favourite go forgets it (item 44). An address that is not http or https is
  refused in the form.
- Verified by: `tests/application/test_keeping_stations.py::TestCustomStations`, `tests/ui/test_radio_own_stations.py`

**FR-R34 A station that keeps failing**
- Requirement: If a station fails `OFFLINE_AFTER_FAILURES` starts in a row,
  then the radio library shall mark it as possibly offline without hiding
  it; the window shall draw it faint with a tooltip saying why wherever
  it is shown; a start shall clear the count. A refused move to another
  device is not a failure of the station (item 43).
- Verified by: `tests/domain/test_radio_library.py::TestHealth`, `tests/application/test_keeping_stations.py::TestHealth`, `tests/ui/test_radio_health.py`

**FR-R35 M3U export and import**
- Requirement: When favourites are exported, the radio library shall write an
  extended M3U, one `#EXTINF:-1,<name>` line and one address per station. When
  one is imported, it shall match each entry to a known station by address
  and add any other as the listener's own. Both are offered from the
  favourites' menu and the File menu in Radio mode (item 44).
- Verified by: `tests/domain/test_radio_library.py::TestM3u`, `tests/application/test_keeping_stations.py::TestImportExport`, `tests/infrastructure/test_atomic_text.py`, `tests/ui/test_radio_own_stations.py::TestM3u`

**FR-R36 Logos**
- Requirement: When a station's logo is wanted, the logo cache shall fetch its
  favicon once over http or https through `station_stream.py` (Oliver's
  ruling), refuse anything not an image or past `LOGO_CAP_BYTES`, keep it under
  Stellody's data directory and answer None until it is held. Where the
  favicon gives nothing, the homepage is asked next (FR-R81).
- Verified by: `tests/infrastructure/test_logo_cache.py`

**FR-R37 Fallback tiles**
- Requirement: If a station has no usable logo, then the interface shall draw
  its initials on the theme's colours, in light and dark alike.
- Verified by: `tests/domain/test_radio_library.py::TestInitials`, `tests/ui/test_station_tiles.py`

## 14. Switching mode

Requirements for moving between Player mode and Radio mode (items 16 to 22 of
section 9). The window's half is `RadioMode` (`ui/radio_mode.py`); the three
tray buttons are `ModeButtons` (`ui/mode_buttons.py`); the flags are
`FlagGrid` (`ui/flag_grid.py`) over the table in `domain/radio_countries.py`,
whose file names live in `shared/resources.py`.

**FR-R38 Entering Radio mode**
- Requirement: When the radio-mode button is pressed, the window shall stop
  the library's playback, show the flags in the main area and show the tray
  Radio mode wears.
- Verified by: `tests/ui/test_radio_mode.py::TestEntering`

**FR-R39 Leaving Radio mode**
- Requirement: When the way-back button is pressed, the window shall stop the
  station and show the library in the view it was left in, with its
  highlight, open album and search as they were.
- Verified by: `tests/ui/test_radio_mode.py::TestLeaving`

**FR-R40 Player mode at launch**
- Requirement: The window shall open in Player mode, whatever mode it was
  closed in.
- Verified by: `tests/ui/test_radio_mode.py::test_the_window_opens_in_player_mode`

**FR-R41 What Radio mode hides**
- Requirement: While in Radio mode, the window shall hide Choose music folder,
  Search, Previous, Next, the discovery group, Rescan, Repair, the List and
  Album art toggle, exclusive output, shuffle, repeat and the rules left with
  nothing to divide, together with the menu entries standing for them.
- Verified by: `tests/ui/test_radio_mode.py::TestWhatIsShown`

**FR-R42 The library's own entries**
- Requirement: While in Radio mode, the window shall not offer Sort Z to A,
  Expand all or Collapse all, since the library is not on show.
- Verified by: `tests/ui/test_radio_mode.py::test_the_menu_offers_what_radio_mode_can_do`

**FR-R43 The mode on the menu bar**
- Requirement: The View menu shall offer Radio mode in Player mode, then
  Player mode and Countries in Radio mode, each doing what its button does.
- Verified by: `tests/ui/test_radio_mode.py::test_the_menu_offers_what_radio_mode_can_do`

**FR-R44 Countries by flag**
- Requirement: When the world button is pressed, the window shall show the
  every-country tile, then each country in `FLAGGED_COUNTRIES` by its English
  name, each under its flag; pressed again, it shall hide them. The button
  shall wear the cross while the flags are shown.
- Verified by: `tests/ui/test_radio_mode.py::TestFlags`, `tests/domain/test_radio_countries.py`

**FR-R45 Flags take the art size**
- Requirement: The flag grid shall draw each flag at the art size chosen on
  the bottom strip, following a change at once.
- Verified by: `tests/ui/test_radio_mode.py::TestFlags::test_the_flags_follow_the_art_size`

**FR-R46 Radio's transport**
- Requirement: While in Radio mode, Stop shall stop the station and Play shall
  be offered only while there is a station to start. The play button and the
  Control menu shall never offer Pause there (item 5): while a station plays
  they show Play, locked out.
- Verified by: `tests/ui/test_radio_mode.py::TestTransport`

**FR-R47 Space in Radio mode**
- Requirement: While in Radio mode, Space over one of the window's views shall
  not choose a row; it shall play the station in hand, else stop it while it
  is connected (item 10).
- Verified by: `tests/ui/test_radio_stations.py::TestSpace`

**FR-R71 A discovery search running**
- Requirement: If Radio mode is asked for while a discovery search runs, then
  the window shall ask whether to stop it, No the default; on yes it shall
  stop the search and enter Radio mode, else stay in Player mode with the
  search running (item 34).
- Verified by: `tests/ui/test_radio_mode.py::TestADiscoverySearchRunning`

**FR-R72 Quitting with a radio errand in flight**
- Requirement: If the application quits while a radio errand still runs,
  then it shall leave without unwinding, reporting the exit code it meant.
  Unwinding over a station still connecting exited with code 127; `os._exit`
  crashed in 15 of 30 such quits, `TerminateProcess` in none of 30.
- Verified by: `tests/ui/test_launch.py::TestHowTheProcessIsLeft`, `tests/ui/test_radio_stations.py::TestPlaying::test_a_station_connecting_is_an_errand_in_flight`, `tests/infrastructure/test_unwinding.py`

**FR-R73 A station follows the output**
- Requirement: When the device in use changes while a station is connected
  (a device chosen, the chosen device returning, a new default followed),
  the window shall connect the station again on that device, without
  recording or counting a second play; a station stopped shall stay stopped
  and a Stop during the move shall hold (item 36). The engine takes a device
  only for the next stream it opens (`use_device` in
  `infrastructure/audio.py`), which is why a move reconnects.
- Verified by: `tests/application/test_radio_playing.py::TestReconnecting`, `tests/ui/test_radio_output.py`

**FR-R75 Play or Stop from a station's menu**
- Requirement: A station's right-click menu, in the grid, the favourites or
  the recently played, shall lead with Stop while that station connects or
  plays and with Play otherwise, each doing what the transport's button does
  (item 39).
- Verified by: `tests/ui/test_radio_sidebar.py::TestMenus`

**FR-R74 The globe waits for a country**
- Requirement: While no country has been chosen and no station's view is
  shown, the window shall show the world button and View > Countries disabled
  (item 37).
- Verified by: `tests/ui/test_radio_flag_clicks.py::TestTheGlobe`, `tests/ui/test_radio_mode.py::test_the_menu_offers_what_radio_mode_can_do`, `tests/ui/test_radio_listening.py::TestTheView::test_a_station_started_fills_the_area`

**FR-R76 Radio mode resets the waveform**
- Requirement: While in Radio mode, the position bar shall draw no track's
  shape and say no track's play count. Both change at once on entering; on
  leaving, the library's are drawn again at once (item 41).
- Verified by: `tests/ui/test_radio_shape.py`

**FR-R77 The flags ship as lossless WebP**
- Requirement: Every packaged build shall ship each flag as lossless WebP
  holding exactly the pixels of its master scaled to the art size; the
  application shall find a flag in that form first, else as its PNG master
  (item 42).
- Verified by: `tests/test_staging.py`, `tests/ui/test_flags.py`

**FR-R49 The flags ship**
- Requirement: Every packaged build shall carry `assets/flags/`, each picture
  scaled to the size album artwork is kept at (Oliver's ruling, item 23).
- Verified by: `tests/test_staging.py`

## 15. A country's stations

Requirements for Phase 5's first step (item 24): choosing a country, its
stations, playing one and naming it along the foot. The window's half is
`RadioStations` (`ui/radio_stations.py`) over `RadioService`
(`application/radio_service.py`), which holds the player, the directory and
the logos. Every call that waits on the network runs through an
`ErrandRunner` (`ui/errand_worker.py`), never on the interface thread.

**FR-R50 A country's stations**
- Requirement: When a flag is chosen (a single click, a double click or
  Enter), the window shall hide the flags and ask the directory for that
  country's stations, most popular first, showing each as its logo with its
  name beneath at the art size. A hovered flag or station tile shall wear the
  ring; the station in hand, in the grid or the sidebar, shall keep it after
  the pointer leaves, one station at a time (item 38).
- Verified by: `tests/ui/test_radio_stations.py::TestChoosingACountry`, `tests/ui/test_radio_flag_clicks.py`, `tests/ui/test_radio_in_hand.py`

**FR-R51 More as the grid is scrolled**
- Requirement: When the station grid is scrolled to its end and the last page
  held `PAGE_SIZE` stations, the window shall ask for the next page and add
  it (item 25).
- Verified by: `tests/ui/test_radio_stations.py::TestPaging`

**FR-R52 The country chosen last**
- Requirement: If a country is chosen while another's search is in flight,
  then the window shall show only the stations of the country chosen last.
- Verified by: `tests/ui/test_radio_stations.py::TestChoosingACountry::test_the_country_chosen_last_wins`

**FR-R53 Nothing found**
- Requirement: If the directory cannot be reached or holds no stations for
  the country, then the window shall say so along the foot.
- Verified by: `tests/ui/test_radio_stations.py::TestChoosingACountry`

**FR-R54 Logos as they arrive**
- Requirement: While a station's logo is not held, the window shall draw its
  fallback tile (FR-R37), then the logo once it is; fallback tiles follow the
  appearance.
- Verified by: `tests/ui/test_radio_stations.py::TestLogos`

**FR-R55 Playing a station**
- Requirement: When a station is chosen (or Play is pressed with one in hand)
  the window shall start it off the interface thread, naming it as connecting
  along the foot until it plays.
- Verified by: `tests/ui/test_radio_stations.py::TestPlaying`

**FR-R56 A station that will not start**
- Requirement: If a station cannot be started, then the window shall say so
  along the foot with the reason it gave.
- Verified by: `tests/ui/test_radio_stations.py::TestPlaying::test_a_refusal_is_said`

**FR-R57 Stopped while connecting**
- Requirement: If Stop is pressed (or Player mode entered) while a station is
  connecting, then the station shall not be heard once it connects.
- Verified by: `tests/ui/test_radio_stations.py::TestPlaying::test_a_stop_while_connecting_holds`

**FR-R58 Named along the foot**
- Requirement: While a station plays, the foot shall name it, with what it
  says is playing when it says; it shall say when the station is reconnecting.
- Verified by: `tests/ui/test_radio_words.py`

## 16. Favourites and recently played

Requirements for Phase 5's second step (items 18 and 26 to 29). The sidebar is
`StationSidebar` (`ui/station_sidebar.py`); the window's half is
`RadioFavourites` (`ui/radio_favourites.py`) over `RadioLibrary`
(`application/radio_library.py`), which `RadioService` holds. The library
reads and writes through the window's own database connection, so every call
is made on the interface thread; SQLite refuses one from any other.

**FR-R59 The sidebar**
- Requirement: While Radio mode is in force, the window shall show a sidebar
  at its left holding Favourites above Recently played, each station as its
  logo and name, beside the flags, the stations and the station playing alike.
- Verified by: `tests/ui/test_radio_sidebar.py::TestShown`

**FR-R60 Made a favourite from its menu**
- Requirement: When Add to favourites is chosen on a station's right-click
  menu, among a country's stations or the recently played, the window shall
  keep it as a favourite, last in order; a station already kept offers Remove
  from favourites instead.
- Verified by: `tests/ui/test_radio_sidebar.py::TestMenus`

**FR-R61 Dragged onto the favourites**
- Requirement: When a station is dropped on the favourites, the window shall
  keep it as a favourite at the place it was dropped; a favourite dropped
  there moves to that place.
- Verified by: `tests/domain/test_radio_library.py::TestPlaced`, `tests/ui/test_radio_sidebar.py::TestDropping`

**FR-R62 Renamed and removed**
- Requirement: When Rename is chosen on a favourite's right-click menu, the
  window shall let its name be edited in place, a blank name restoring the
  station's own; when Remove is chosen, it shall forget the favourite.
- Verified by: `tests/ui/test_radio_sidebar.py::TestMenus`

**FR-R63 Played from the sidebar**
- Requirement: When a station in the sidebar is chosen with Enter or a double
  click, the window shall play it (FR-R55); while the sidebar has the
  keyboard, its highlighted station is the one Play and Space start.
- Verified by: `tests/ui/test_radio_sidebar.py::TestPlaying`

**FR-R64 What was played and for how long**
- Requirement: When a station starts, the window shall record the play and
  show the station first among the recently played; when it is stopped,
  replaced or the application quits, the window shall keep how long it
  played (FR-R32). A station that falls silent by itself is counted until it
  is stopped or replaced.
- Verified by: `tests/application/test_keeping_stations.py::TestHistory`, `tests/ui/test_radio_sidebar.py::TestRecording`

**FR-R65 Logos in the sidebar**
- Requirement: The sidebar shall draw each station's logo once held and its
  fallback tile until then (FR-R54), from the same logos the grid draws.
- Verified by: `tests/ui/test_radio_sidebar.py::TestShown`

## 17. Filter for stations

Requirements for Phase 5's last step (items 13 and 30 to 33). The rule is
`StationFilter` (`domain/radio_filter.py`); the dialog is
`StationFilterDialog` (`ui/station_filter_dialog.py`); the window's half is
`RadioFiltering` (`ui/radio_filtering.py`). The lists to choose from come from
the directory through `RadioService.facets`, off the interface thread.

**FR-R66 Filter in Radio mode**
- Requirement: When Filter is chosen in Radio mode, the window shall fetch
  the language, genre and codec lists off the interface thread, then offer
  each with Any first and the minimum bitrate as `BITRATE_STEPS`, holding the
  filter in force, every name shown capitalised (item 46); Clear shall set
  every choice back to Any.
- Verified by: `tests/ui/test_radio_filter.py::TestTheDialog`, `tests/domain/test_station_filter_rule.py`

**FR-R67 The filter narrows the stations**
- Requirement: When a filter is accepted, the window shall ask for the
  country shown again narrowed by it; it shall narrow every country chosen after
  it until it is cleared (item 33); pages that follow keep it.
- Verified by: `tests/domain/test_station_filter_rule.py`, `tests/ui/test_radio_filter.py::TestNarrowing`

**FR-R68 A filter that is on says so**
- Requirement: While a filter is on in Radio mode, the Filter button shall be
  held down with a tooltip naming what it asks for; Player mode's own filter
  shall be shown again, unchanged, on the way back. The amber pulse and the
  status line saying the library's filter is hiding what a search matched
  belong to Player mode's search: Radio mode's filter never starts them and
  entering Radio mode takes them away.
- Verified by: `tests/ui/test_radio_filter.py::TestTheButton`

**FR-R69 Nothing matching**
- Requirement: If no station of the country matches the filter, then the
  window shall say so along the foot, naming the filter.
- Verified by: `tests/ui/test_radio_filter.py::TestNarrowing`

**FR-R70 Lists out of reach**
- Requirement: If the lists cannot be fetched, then the window shall say so
  along the foot and open no dialog.
- Verified by: `tests/ui/test_radio_filter.py::TestTheDialog`

## 18. The station playing

Items 47 to 49. The words are `station_details` (`ui/station_words.py`); the
page is `StationView` (`ui/station_view.py`); the window's half is
`RadioListening` (`ui/radio_listening.py`).

**FR-R78 Time listened**
- Requirement: While in Radio mode, the position bar shall draw no marker and
  take no seek; its clock shall say how long the station in hand has been
  heard, from the frames played: 1,323,000 frames at 44,100 Hz reads `0:30`.
  With no station heard it reads `0:00` (item 47).
- Verified by: `tests/ui/test_radio_listening.py::TestTheClock`

**FR-R79 The station view**
- Requirement: When a station starts, the radio area shall show its view in
  place of the flags or the stations: its picture (the logo, else its initials
  tile) at `STATION_VIEW_PX` and its details. The globe shall show the flags;
  Stop shall show again what was shown before the station started. While a
  station plays, a click on the foot's line or Go to playing station shall
  bring the view back (item 48). A keyboard on the page the view replaces shall go to
  Stop, so Space stops the station; Stop shall give it back to the page shown
  again, so Space plays once more (item 10).
- Verified by: `tests/ui/test_radio_listening.py::TestTheView`;
  `tests/ui/test_radio_stations.py::TestSpace`

**FR-R80 The station's details**
- Requirement: The view shall say, one line each and leaving out any it has
  nothing for: the name; what is playing, as the foot words it; the country
  and the language; the genres; the codec and bitrate; the homepage, as a link
  opened in the browser. Names are capitalised (item 46). A station named Jazz
  FM in the United Kingdom, language `english`, genres `jazz` and `smooth
  jazz`, MP3 at 128 kbps, playing `Some Artist - Night Train`, reads:
  `Jazz FM`, `Night Train, Some Artist`, `United Kingdom, English`,
  `Jazz, Smooth jazz`, `MP3, 128 kbps`, then its homepage (item 49).
- Verified by: `tests/ui/test_station_words.py`, `tests/ui/test_radio_listening.py::TestTheView`

**FR-R81 A logo from the homepage**
- Requirement: If a station's favicon is missing, cannot be fetched or is not
  worth showing (FR-R36), then the logo cache shall read its homepage over http
  or https through `station_stream.py` (no further than `HOMEPAGE_CAP_BYTES`)
  and try the pictures it names in turn, at most `MOST_TRIED`: touch icons,
  then icons, each the largest stated first; then `/apple-touch-icon.png` and
  `/favicon.ico`; then `og:image` (item 50). The first worth showing is kept as
  FR-R36 keeps a favicon. A station where none is worth showing is recorded
  unfound and not asked about again; one an earlier release recorded refused
  has its homepage asked once, its favicon not again. A page whose head names
  an apple touch icon, an icon of 192 pixels and one of 32, then `og:image`,
  is tried in that order.
- Verified by: `tests/domain/test_station_icons.py`, `tests/infrastructure/test_logo_cache.py::TestTheHomepage`, `tests/infrastructure/test_station_stream.py::TestHomepages`

**FR-R82 Nothing to size over one station**
- Requirement: While Radio mode's area shows the station playing (FR-R79), the
  art size button and its menu entries shall be disabled, since the station
  is drawn at one size of its own. The flags, the stations, Stop, the globe
  and Player mode give it back; over the list it stays disabled as ever
  (Oliver's ruling, 2026-12-08).
- Verified by: `tests/ui/test_radio_listening.py::TestTheSizeButton`

**FR-R83 A lost device stops the station, ready to play again**
- Requirement: When the device a station plays on goes away, the station
  shall be disconnected and read as stopped, staying in hand and in view; the
  play button shall be offered for it and the status line shall say so. One
  press of Play shall connect it again wherever the output now is. Nothing
  shall start by itself when a device returns, as a library track's pause
  stands (FR-O15). The engine tells of the device going from the feeder the
  moment its write fails, which is before the system reports it, so no poll
  is needed. Reported by Oliver on 2026-12-08: the station still read as
  playing, so Play was locked out and replaying took a Stop (or the globe and
  back). Oliver ruled on the behaviour the same day.
- Verified by: `tests/application/test_radio_playing.py::TestALostDevice`, `tests/infrastructure/test_pausing_is_not_an_ending.py::TestADeviceThatFailsWhilePlaying`, `tests/ui/test_radio_listening.py::TestALostDevice`, `tests/ui/test_output_composition.py::test_the_device_going_reaches_the_window`, plus the unplug repeated on a build carrying the change.
