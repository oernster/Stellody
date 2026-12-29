# Radio mode

Radio mode's specification: the notes it rests on (sections 1 to 8), the
rulings (section 9) and the requirements, each naming its test (sections 11 to
18). Where this file and the code disagree, the code wins. An item in section 9
changes only once Oliver has ruled on it.

## 1. Stack

The stack is README.md's Stack table; the layers are ARCHITECTURE.md's Layers.
Radio code follows those layers rather than the plan's `radio/` tree: rules in
`domain`, use cases and ports in `application`, HTTP, FFmpeg and SQLite
adapters in `infrastructure`, views in `ui`.

## 2. The audio pipeline

The chain is ARCHITECTURE.md's Playback. A stream source joins it thus:

- **The device opens before the source.** `Transport._load_current` builds the
  `OutputRequest` from the probed `Track` (rate, depth); `load` opens the
  stream, then the reader. A station's rate is known only once connected, so
  radio connects first.
- **`read` runs under `session.lock`**, also taken by `position()` (asked by
  the interface's poll) and `seek`; a read waiting on the network there stalls
  the window, so a stream source reads its own buffer, filled by a network
  thread.
- **`PacketReader` cannot play a live stream:** `_slice_frames` takes the
  length from `stream.duration`, which a live stream lacks, so `frame_count`
  is nought and the first `read` ends the track; `seek` reopens the container,
  which a live stream cannot do.
- **The visualiser taps after the write and before the volume** (`Meter.measure`
  on the equalised block), so it ignores the volume; this alone differs from
  the plan's order (EQ, volume, tap).

Any `AudioSource` reader reaches the chain unchanged, so the plan's audio-path
rule is met by a new reader plus a new way to open the session; nothing
bypasses the chain.

## 3. Can the decoder take network streams?

Measured on the venv's PyAV against a loopback HTTP server on 127.0.0.1 (no
internet), serving each shape from `http.server` and opening it with `av.open`.

| Case | Result |
|---|---|
| HTTP MP3, Icecast style | **Yes**, decodes the whole stream |
| End of a stream with no `Content-Length` | `av.error.OSError` errno 5 after the last frame; a drop and an end look alike |
| `stream.duration` of a live HTTP stream | `None` (stated with `Content-Length`) |
| ICY headers (`icy-name`, `icy-genre`) | **Yes**, in `container.metadata` at open |
| ICY `StreamTitle` at open | **Yes**, in `container.metadata` |
| ICY `StreamTitle` changing mid-stream | **No**, a later title never reaches `container.metadata` |
| HLS (`.m3u8` plus `.ts` segments, AAC) | **Yes**, through FFmpeg's `hls` demuxer |
| HLS ID3 timed metadata | Not measured |
| MP3, AAC (ADTS), FLAC, Ogg Opus from a non-seekable file-like object | **Yes**, through `av.open(fileobj, format=...)` |
| Ogg Vorbis | Decoder present; not measured (no Vorbis encoder for a fixture) |
| HTTPS | Likely: `https://` against a plain server fails with `UnknownError` (a handshake), not `ProtocolNotFoundError` as an unknown scheme does; no real TLS fetch |
| What FFmpeg sends | `User-Agent: Lavf/<version>` and `Icy-MetaData: 1` on every request, HLS included |
| macOS and Linux builds | Not measured; each wheel carries its own FFmpeg |

So Stellody owns the HTTP connection for Icecast and Shoutcast streams
(`infrastructure/station_stream.py`): it sends its own user agent, parses
`icy-metaint` blocks itself (the only way to see a title change) and hands the
audio bytes to PyAV as a file-like object. HLS is opened by FFmpeg with its
`user_agent` option set. Either way a network thread fills a buffer the reader
drains (`infrastructure/live_reader.py`).

## 4. The interface

The trays, menus and keys are ARCHITECTURE.md's The window and the keyboard.
Radio mode changes them thus: the mode button and the way back hold the top
tray's far left (items 9 and 19), the world button beside them (item 14);
Choose music folder sits on the bottom strip right of Donate (item 40); what
hides is FR-R41 and FR-R42; View holds the mode entries (FR-R43); Ctrl+J is Go
to playing station; Space plays and stops (item 10); station logos and flags
take the art size button's `CoverSize` (item 11); `ui/radio_listening.py`
shows the station playing in place of the grid (section 18). Every picture
button bar the volume slider and donate is mirrored on the menu bar (Oliver's
ruling); `tests/ui/test_menu_sweep.py` asserts it.

## 5. Settings and persistence

Radio data is tables in the library database (item 7, section 13), added by a
numbered idempotent step in `infrastructure/database_schema.py`; backups
(`BACKUP.md`) record its schema range. Logos are kept under `data_dir()`
(`infrastructure/paths.py`). Only the modules listed by
`tests/structural/test_readonly.py` write to disk (invariant 2).

## 6. Theming

Fallback tiles take their colours from `ui/palette.py`, the only home of
colour values, in light and dark alike.

## 7. The guide

`guide_radio.py` holds the Radio mode topic; `tests/ui/test_guide.py` fails
the suite for a button with no guide entry.

## 8. The website

The site is `docs/` in this repository, published by pushing `main`
(DEVELOPMENT.md); nothing mirrors it elsewhere.

## 9. Where the plan meets a settled rule

Each item is settled unless it says it is open.

1. **Public internet radio is the one exception to streaming staying Not
   planned** in `PLAN.md` (Oliver's ruling).
2. **Invariant 12 names the Radio Browser client and the station stream
   reader** (Oliver's ruling), playback's only way to the network.
3. **Hosts** (Oliver's ruling): the Radio Browser client keeps to
   `*.api.radio-browser.info`. A station stream reaches any host over http or
   https only, redirects likewise, opening only a URL from the directory, a
   favourite or a listener-added station; the same module fetches logos
   (Oliver's ruling) and homepages (item 50) by that rule, so invariant 12
   stays at six.
4. **PyAV joins the offline guard** (Oliver's ruling): `NETWORK_LIBRARIES` in
   `tests/structural/test_offline.py` omits `av`, yet `av.open(url)` was
   measured reaching a server. `AV_PERMITTED` there names the three modules
   that may import PyAV; only `station_stream.py` hands it an address.
5. **No pause in Radio mode** (Oliver's ruling): Play and Stop only; Play
   always joins the broadcast live.
6. **Invariant 17** builds the discovery user agent from the name, the version
   and one fixed contact address; the plan's user agent fits that shape.
7. **Radio data is tables in the library database** (Oliver's ruling), added
   by a numbered step in `database_schema.py`; no separate `radio.db`.
8. **No exclusive output in Radio mode** (Oliver's ruling): its button and
   Sound menu entry are hidden; the guide's Radio mode section says it is
   absent. Player mode keeps it as it is (`follow_song` in `ui/switches.py`).
9. **The way back to Player mode is `assets/application-icon.png`** (Oliver's
   ruling), a tray button shown in Radio mode only (Oliver's ruling) rather
   than the title bar's icon, resolved by `player_mode_icon_path`;
   `application_icon_path` resolves `stellody.ico` for the taskbar.
10. **Space does not choose a row in Radio mode** (Oliver's ruling); in Player
    mode it does, exactly as Enter (`ui/activating.py`). In Radio mode Space
    plays the station in hand and stops it while it plays (Oliver's ruling).
11. **Station logos take Player mode's art sizes** (Oliver's ruling): the same
    `CoverSize` choices on the same cycling button.
12. **Hidden in Radio mode** (Oliver's ruling): Search, Rescan, Repair, the
    List/Album art toggle and the top tray's discovery group (its bars,
    Discover and Unanswered artists). **Shown:** the visualiser style button.
13. **Filter stays in Radio mode and narrows the stations** (Oliver's ruling)
    by language, genre, codec and minimum bitrate, behind the Filter button
    rather than a row above the grid; not by country, which the flags choose
    (item 14).
14. **Countries by flag** (Oliver's ruling). The `assets/flags/world.png`
    button, directly right of the application icon button, shows the flags of
    `assets/flags/` in the main area, each named beneath at the art size; a
    flag shows its country's stations, the world tile every country. Only the
    tray button wears the cross (`struck_through`, as mute's) while the flags
    show, saying what a press would do. Names and country codes come from a
    table, not file names, two being misspelt (`phillipines.png`,
    `south-africe.png`). The flags replace a country filter (Oliver's ruling).
15. **Coverage:** radio code in domain and application is held to the gate's
    100% branch.
16. **Switching mode stops the other mode's audio** (Oliver's ruling): one
    audio chain plays one source at a time.
17. **Stellody always opens in Player mode** (Oliver's ruling); the mode is
    not saved between runs.
18. **Favourites and recently played sit in a sidebar; there are no chips**
    (Oliver's ruling). The flag grid chooses a country whose stations fill the
    main area as Player mode's grid does. Favourites follow Safari's model
    (Oliver's ruling): logo and name; reordered by dragging; renamed and
    removed from a right-click menu.
19. **The radio-mode button and the way back share one place** (Oliver's
    ruling): the top tray's far left, the one place that does not shift
    between modes (Choose music folder hides in Radio mode), so the modes
    toggle without the pointer moving: `radio-mode.png` in Player mode,
    `application-icon.png` in Radio mode, the world button directly right.
20. **Choose music folder is hidden in Radio mode** (Oliver's ruling).
21. **Previous and Next are hidden in Radio mode** (Oliver's ruling); its
    transport is Play and Stop.
22. **The world button shows and hides the flags; a flag lists its country's
    stations** (Oliver's ruling).
23. **The flags ship at the size album artwork is kept at** (Oliver's ruling):
    `THUMBNAIL_PX` in `infrastructure/artwork.py`, read by `art_edge_px()`.
24. **Radio mode holds a country's stations named along the foot, the
    favourites and recent sidebar and Filter** (Oliver's ruling).
25. **A country's stations arrive as the grid is scrolled** (Oliver's ruling):
    `PAGE_SIZE` at a time, the next page asked for at the end of the grid.
26. **The sidebar sits on the left** (Oliver's ruling), as Safari's does.
27. **The sidebar is always shown in Radio mode** (Oliver's ruling), beside
    the flags, the stations and the station playing alike; nothing hides it.
28. **A station becomes a favourite from its right-click menu or by being
    dragged onto the favourites** (Oliver's ruling).
29. **The sidebar holds two sections** (Oliver's ruling): Favourites above,
    Recently played beneath, at most `RECENT_LIMIT` of them.
30. **Filter's genres are the directory's most used tags** (Oliver's ruling),
    biggest first, as the directory has them, places and words such as
    "music" left in.
31. **A filter asks for one genre at most** (Oliver's ruling).
32. **The minimum bitrate is chosen from steps** (Oliver's ruling): any, 64,
    128, 192, 256 or 320 kbps (`BITRATE_STEPS`).
33. **A filter lasts until it is cleared** (Oliver's ruling): it narrows every
    country chosen while it is on and is not saved between runs.
34. **A discovery search running is stopped before Radio mode, if the listener
    agrees** (Oliver's ruling); Radio mode hides discovery's bars and its stop,
    so a run is never left going out of sight.
35. **A station played is counted with the directory** (Oliver's ruling): its
    identity goes to Radio Browser's click count (FR-R13), said plainly
    wherever Stellody says what leaves the machine.
36. **A station follows the output device as a track does** (Oliver's ruling):
    moved by connecting again, the same listen, not a second play.
37. **The globe waits for a country** (Oliver's ruling): the world button and
    View > Countries are disabled in Radio mode until a country is chosen,
    since putting the flags away before then shows nothing; while a station's
    view is shown they are offered, both being somewhere to go (FR-R79).
38. **A hovered flag or station wears the green ring** (Oliver's ruling), as a
    hovered control does; a single click chooses a flag. The station in hand
    (grid or sidebar) keeps the ring after the pointer leaves, so Play plainly
    starts that one; one station wears it at a time.
39. **Every station's right-click menu leads with Play or Stop** (Oliver's
    ruling): Stop for the station connecting or playing, Play for any other.
40. **Choose music folder moves to the bottom strip** (Oliver's ruling),
    directly right of Donate: used about once, it gives the top tray's far left
    to the mode button (item 19).
41. **Radio mode resets the waveform** (Oliver's ruling): from entry the
    position bar is flat, never a library track's shape; the library's play
    count beside it goes too.
42. **The flags ship as lossless WebP** (Oliver's ruling): the PNG masters'
    pixels at the art size in about three quarters of the bytes (5,914 KB to
    4,521 KB, measured). The masters in `assets/flags/` stay PNG.
43. **A station that keeps failing is marked, never hidden** (Oliver's ruling):
    every start and failed start is reported to the radio library; a station
    marked possibly offline wears a quiet mark where it is shown.
44. **The listener's own stations and M3U are offered** (Oliver's ruling): a
    station added by address joins the favourites; favourites are exported and
    imported as M3U from the favourites menu and the File menu.
45. **No votes are sent** (Oliver's ruling): voting is removed; the play count
    (item 35) is the one thing a play tells the directory.
46. **Filter names start with a capital** (Oliver's ruling): the directory's
    lower-case names show with the first letter raised (`capitalised`) in the
    dialog and wherever a filter is worded; the search sends the directory's
    own spelling.
47. **A station shows how long it has been heard, not a position** (Oliver's
    ruling): a live stream has no length, so in Radio mode the position bar
    has no marker and no seek; its clock counts the time listened.
48. **The station playing fills the area** (Oliver's ruling): its logo and
    details replace the flags or the stations; the globe goes back to the
    flags, Stop to what was shown before.
49. **The station view says everything known** (Oliver's ruling): what is
    playing, where from and in what language, the genres, the codec and
    bitrate; the homepage, as a link.
50. **A station's homepage is the second source of its logo** (Oliver's
    ruling): failing a usable favicon, the homepage's named pictures are
    tried, icons before `og:image`. Measured over the hundred most played: the
    favicon left 28 (United Kingdom) and 40 (United States) as initials tiles;
    homepages rescued 23 and 22. Others' logo services were refused: each
    would be sent every station's address.

## 10. Baseline

Every change is held to `gate.ps1` green: black, flake8 and ruff clean, the
whole suite passing, domain and application at 100% branch coverage.

## 11. The directory client

`RadioDirectory` (`application/radio_directory.py`) asks through the
`DirectoryTransport` and `MirrorRecords` ports (`application/radio_ports.py`),
satisfied by `infrastructure/radio_browser.py`. Constants live in
`domain/radio.py` unless said.

- **FR-R1** When the directory needs a server and holds no current list, it
  shall ask the `MIRROR_SERVICE` record and keep each target inside
  `MIRROR_FAMILY`.
  `tests/application/test_radio_directory.py::TestFindingMirrors::test_the_service_record_names_the_mirrors`
- **FR-R2** If the service record answers no target inside `MIRROR_FAMILY`,
  then the directory shall read the mirrors from `SERVERS_PATH` on
  `ALL_MIRRORS_HOST`.
  `tests/application/test_radio_directory.py::TestFindingMirrors::test_a_silent_record_falls_back_to_the_server_list`
- **FR-R3** If neither the record nor the server list names a mirror, then the
  directory shall use `FALLBACK_MIRRORS`.
  `tests/application/test_radio_directory.py::TestFindingMirrors::test_both_failing_falls_back_to_the_built_in_mirrors`
- **FR-R4** The directory shall try the mirrors in the order its injected
  shuffle gives.
  `tests/application/test_radio_directory.py::TestFindingMirrors::test_the_mirrors_are_tried_in_the_shuffled_order`
- **FR-R5** If a request to a mirror fails, then the directory shall ask the
  next; it shall keep asking the mirror that answered.
  `tests/application/test_radio_directory.py::TestFailingOver`
- **FR-R6** If every mirror fails a request, then the directory shall raise
  `DirectoryUnreachableError` and find the mirrors again at the next request.
  `tests/application/test_radio_directory.py::TestFailingOver::test_every_mirror_failing_is_unreachable`,
  `tests/application/test_radio_directory.py::TestFailingOver::test_every_mirror_failing_sends_the_next_ask_to_find_them_again`
- **FR-R7** The directory shall keep a mirror list for `MIRROR_LIST_KEEP_S`
  from when it was found, then find it again.
  `tests/application/test_radio_directory.py::TestFindingMirrors::test_the_list_is_found_again_after_a_day`
- **FR-R8** The transport shall send `USER_AGENT` from
  `infrastructure/courtesy.py` with every request and no other user agent.
  `tests/infrastructure/test_radio_browser.py::test_every_request_names_stellody`,
  `tests/structural/test_user_agent.py::test_the_radio_client_sends_that_agent_and_no_other`
- **FR-R9** When a search is asked, the directory shall request `SEARCH_PATH`
  with the query's name, country code, language, tags, codec, minimum bitrate,
  order, direction, `PAGE_SIZE` and offset, hiding broken stations unless the
  query says otherwise. `tests/domain/test_radio.py::TestTheQuery`,
  `tests/application/test_radio_directory.py::TestSearching`
- **FR-R10** The directory shall take a station's stream address from
  `url_resolved`, else `url`; it shall drop an entry with no uuid, no name or
  no http or https address. `tests/domain/test_radio.py::TestReadingAStation`
- **FR-R11** While an identical search was answered within `SEARCH_KEEP_S`,
  the directory shall answer it from memory.
  `tests/application/test_radio_directory.py::TestSearching::test_a_repeated_search_is_answered_from_memory`
- **FR-R12** When the countries, languages, tags or codecs are asked, the
  directory shall request that list once per `FACET_KEEP_S`, biggest first by
  station count, at most `FACET_LIMIT` long. Rationale: asked plainly, the tag
  list comes back alphabetical and cut off at "air", without "pop", "rock" or
  "jazz". `tests/domain/test_radio.py::TestFacets`,
  `tests/application/test_radio_directory.py::TestFacets`
- **FR-R13** When a play is counted, the directory shall request `CLICK_PATH`
  for that station once; if no mirror answers, then it shall report False
  rather than raise. `tests/domain/test_radio.py::TestDirectoryAnswer`,
  `tests/application/test_radio_directory.py::TestCounting`
- **FR-R14** The directory client shall offer no way to vote for a station
  (item 45).
  `tests/application/test_radio_directory.py::TestCounting::test_the_directory_offers_no_way_to_vote`
- **FR-R15** If a station identity is not in UUID form, then the directory
  shall refuse it before any request.
  `tests/application/test_radio_directory.py::TestCounting::test_a_malformed_identity_is_refused_unasked`
- **FR-R16** The transport shall request only https addresses inside
  `MIRROR_FAMILY`, refusing any other address and any redirect leaving it.
  `tests/infrastructure/test_radio_browser.py::TestWhereItMayGo`
- **NFR-R-PRIV-001** A request carries only what the listener asked (the
  search terms, the facet kind or a station's identity) plus the user agent
  and an `Accept` header naming JSON; nothing about the library or the
  machine.

The directory asks only when called, never on a timer. `tools/radio_search.py`
asks the live directory by hand, never from the suite; `--check-fallbacks`
asks each of `FALLBACK_MIRRORS` in turn. The service record and the server
list each name one mirror, `de1`; the plan's `nl1` and `at1` do not resolve,
so `FALLBACK_MIRRORS` holds `de1` alone (Oliver's ruling). The record was read
on the main thread under a `QCoreApplication`; a lookup from a worker thread
in the running application is not measured.

## 12. Playing a station

The use case is `RadioPlayer` (`application/radio_playing.py`); the stream is
opened by `infrastructure/station_stream.py` (one of invariant 12's six),
buffered by `infrastructure/live_reader.py` and fed by the engine's own feeder
(`WasapiPlayback.load_live`). Constants live in `domain/streaming.py` unless
said.

- **FR-R17** When a station's address answers with a PLS or M3U playlist
  holding no `#EXT-X-` line, the stream opener shall try each http or https
  entry in order until one plays. `tests/domain/test_streaming.py::TestPlaylists`,
  `tests/infrastructure/test_station_stream.py::TestResolving`
- **FR-R18** When a station's address answers with a playlist holding an
  `#EXT-X-` line, the stream opener shall hand that address to FFmpeg's HLS
  demuxer with `USER_AGENT`.
  `tests/domain/test_streaming.py::TestPlaylists::test_a_playlist_with_media_tags_is_hls`,
  `tests/infrastructure/test_station_stream.py::TestResolving::test_hls_is_decoded`
- **FR-R28** If a station's address redirects to a scheme other than http or
  https, then the stream opener shall refuse it (Oliver's ruling).
  `tests/infrastructure/test_station_stream.py::TestResolving::test_a_redirect_to_another_scheme_is_refused`
- **FR-R19** When a station is played, the radio player shall report
  `StreamState.CONNECTING` until `PREBUFFER_S` of sound is decoded; if that
  takes longer than `STARTUP_TIMEOUT_S`, then it shall raise
  `StationUnavailableError`. `tests/infrastructure/test_live_reader.py::TestStarting`,
  `tests/application/test_radio_playing.py`
- **FR-R20** If a playing stream drops, then the live reader shall report
  `StreamState.RECONNECTING` and connect again after each delay in
  `RECONNECT_DELAYS_S`, then every `RECONNECT_STEADY_S`, until
  `RECONNECT_GIVE_UP_S` has passed since the drop.
  `tests/domain/test_streaming.py::TestReconnecting`, `tests/infrastructure/test_live_reader.py::TestReconnecting`
- **FR-R21** If no connection succeeds within `RECONNECT_GIVE_UP_S`, then the
  live reader shall report `StreamState.FAILED` and end the stream.
  `tests/infrastructure/test_live_reader.py::TestReconnecting::test_it_gives_up_after_the_limit`
- **FR-R22** When playback stops, the live reader shall end its connection and
  every pending reconnection. `tests/infrastructure/test_live_reader.py::TestStopping`
- **FR-R23** While a stream carries ICY metadata, the stream opener shall
  report each `StreamTitle`, trimmed with runs of spaces collapsed, split into
  artist and title at the first `TITLE_SEPARATOR`.
  `tests/domain/test_streaming.py::TestTitles`, `tests/infrastructure/test_station_stream.py::TestTitles`
- **FR-R24** The engine shall feed a station's sound through the equalizer,
  the volume, the visualiser's meter and the chosen device exactly as it feeds
  a track, in shared mode only (Oliver's ruling).
  `tests/infrastructure/test_live_playback.py`
- **FR-R25** While the live reader holds less sound than a block, it shall
  hand back what it holds padded with silence, without waiting.
  `tests/infrastructure/test_live_reader.py::TestReading`
- **FR-R26** The radio player shall offer play and stop and no pause, so play
  always joins the broadcast live (Oliver's ruling).
  `tests/application/test_radio_playing.py`
- **FR-R27** If a station decodes to more than two channels, then the radio
  player shall refuse it with `StationUnavailableError`.
  `tests/application/test_radio_playing.py::test_more_than_two_channels_is_refused`
- **NFR-R-PRIV-002** A station is sent the request for its address, the user
  agent and `Icy-MetaData: 1`; nothing else.

**Only the station's own thread closes its stream.** `LiveReader.close` asks
the stream to end (`interrupt`); freeing the decoder from another thread mid
decode ends the process with exit code 3. Held by
`tests/infrastructure/test_live_reader.py::TestStopping::test_closing_ends_the_connection_and_the_thread`.

**By hand:** `tools/radio_play.py` plays a live station through the chain on a
real device; a listener judges the equalizer and volume (`--eq-test`,
`--volume-test`). HLS is decoded only on loopback.

**Known limit.** A Shoutcast server answering with an `ICY 200 OK` status line
rather than HTTP is refused by Python's HTTP client; how many do so is not
measured.

## 13. Keeping stations

The tables live in the library database (Oliver's ruling), created by schema
step 2 (`infrastructure/radio_rows.py`, through `database_schema.py`); nothing
touches a music file. The use case is `RadioLibrary`
(`application/radio_library.py`) over the `RadioStore` port; rules live in
`domain/radio_library.py`.

- **FR-R30** When a station is made a favourite, the radio library shall keep
  everything needed to play it (name, both addresses, logo address), so it
  plays with the directory unreachable.
  `tests/infrastructure/test_radio_store.py::TestFavourites`
- **FR-R31** The radio library shall list favourites in the order the listener
  set; a renamed favourite shall show its chosen name.
  `tests/application/test_keeping_stations.py::TestFavourites`
- **FR-R32** When a station has played, the radio library shall record when
  and for how long; the recent list shall hold each station once, newest
  first, at most `RECENT_LIMIT` of them.
  `tests/application/test_keeping_stations.py::TestHistory`
- **FR-R33** When the listener adds a station by address (the favourites' menu
  or the File menu, Radio mode only), the radio library shall keep it under an
  identity outside the directory's form, so it is never counted or sent to the
  directory. It joins the favourites; letting the favourite go forgets it
  (item 44). An address not http or https is refused in the form.
  `tests/application/test_keeping_stations.py::TestCustomStations`, `tests/ui/test_radio_own_stations.py`
- **FR-R34** If a station fails `OFFLINE_AFTER_FAILURES` starts in a row, then
  the radio library shall mark it possibly offline without hiding it; the
  window shall draw it faint with a tooltip saying why wherever it is shown; a
  start clears the count. A refused move to another device is not a failure of
  the station (item 43). `tests/domain/test_radio_library.py::TestHealth`,
  `tests/application/test_keeping_stations.py::TestHealth`, `tests/ui/test_radio_health.py`
- **FR-R35** When favourites are exported, the radio library shall write an
  extended M3U, one `#EXTINF:-1,<name>` line and one address per station; when
  one is imported, it shall match each entry to a known station by address and
  add any other as the listener's own. Both are offered from the favourites'
  menu and the File menu in Radio mode (item 44).
  `tests/domain/test_radio_library.py::TestM3u`, `tests/application/test_keeping_stations.py::TestImportExport`,
  `tests/infrastructure/test_atomic_text.py`, `tests/ui/test_radio_own_stations.py::TestM3u`
- **FR-R36** When a station's logo is wanted, the logo cache shall fetch its
  favicon once over http or https through `station_stream.py` (Oliver's
  ruling), refuse anything not an image or past `LOGO_CAP_BYTES`, keep it under
  Stellody's data directory and answer None until it is held. Where the favicon
  gives nothing, the homepage is asked next (FR-R81).
  `tests/infrastructure/test_logo_cache.py`
- **FR-R37** If a station has no usable logo, then the interface shall draw its
  initials on the theme's colours, in light and dark alike.
  `tests/domain/test_radio_library.py::TestInitials`, `tests/ui/test_station_tiles.py`

## 14. Switching mode

Moving between Player mode and Radio mode (items 16 to 22). The window's half
is `RadioMode` (`ui/radio_mode.py`); the three tray buttons are `ModeButtons`
(`ui/mode_buttons.py`); the flags are `FlagGrid` (`ui/flag_grid.py`) over the
table in `domain/radio_countries.py`, whose file names live in
`shared/resources.py`.

- **FR-R38** When the radio-mode button is pressed, the window shall stop the
  library's playback, show the flags in the main area and show Radio mode's
  tray. `tests/ui/test_radio_mode.py::TestEntering`
- **FR-R39** When the way-back button is pressed, the window shall stop the
  station and show the library in the view it was left in, with its
  highlight, open album and search as they were.
  `tests/ui/test_radio_mode.py::TestLeaving`
- **FR-R40** The window shall open in Player mode, whatever mode it was closed
  in. `tests/ui/test_radio_mode.py::test_the_window_opens_in_player_mode`
- **FR-R41** While in Radio mode, the window shall hide Choose music folder,
  Search, Previous, Next, the discovery group, Rescan, Repair, the List and
  Album art toggle, exclusive output, shuffle, repeat and the rules left with
  nothing to divide, with the menu entries standing for them.
  `tests/ui/test_radio_mode.py::TestWhatIsShown`
- **FR-R42** While in Radio mode, the window shall not offer Sort Z to A,
  Expand all or Collapse all, since the library is not on show.
  `tests/ui/test_radio_mode.py::test_the_menu_offers_what_radio_mode_can_do`
- **FR-R43** The View menu shall offer Radio mode in Player mode, then Player
  mode and Countries in Radio mode, each doing what its button does.
  `tests/ui/test_radio_mode.py::test_the_menu_offers_what_radio_mode_can_do`
- **FR-R44** When the world button is pressed, the window shall show the
  every-country tile, then each country in `FLAGGED_COUNTRIES` by its English
  name under its flag; pressed again, it shall hide them. The button shall
  wear the cross while the flags are shown.
  `tests/ui/test_radio_mode.py::TestFlags`, `tests/domain/test_radio_countries.py`
- **FR-R45** The flag grid shall draw each flag at the art size chosen on the
  bottom strip, following a change at once.
  `tests/ui/test_radio_mode.py::TestFlags::test_the_flags_follow_the_art_size`
- **FR-R46** While in Radio mode, Stop shall stop the station and Play shall be
  offered only while there is a station to start. The play button and the
  Control menu shall never offer Pause there (item 5): while a station plays
  they show Play, locked out. `tests/ui/test_radio_mode.py::TestTransport`
- **FR-R47** While in Radio mode, Space over one of the window's views shall
  not choose a row; it shall play the station in hand, else stop it while it
  is connected (item 10). `tests/ui/test_radio_stations.py::TestSpace`
- **FR-R71** If Radio mode is asked for while a discovery search runs, then
  the window shall ask whether to stop it, No the default; on yes it shall
  stop the search and enter Radio mode, else stay in Player mode with the
  search running (item 34).
  `tests/ui/test_radio_mode.py::TestADiscoverySearchRunning`
- **FR-R72** If the application quits while a radio errand still runs, then it
  shall leave without unwinding, reporting the exit code it meant. Rationale:
  unwinding over a station still connecting exited with code 127; `os._exit`
  crashed in 15 of 30 such quits, `TerminateProcess` in none of 30.
  `tests/ui/test_launch.py::TestHowTheProcessIsLeft`, `tests/infrastructure/test_unwinding.py`,
  `tests/ui/test_radio_stations.py::TestPlaying::test_a_station_connecting_is_an_errand_in_flight`
- **FR-R73** When the device in use changes while a station is connected (a
  device chosen, the chosen device returning, a new default followed), the
  window shall connect the station again on that device without recording or
  counting a second play; a station stopped stays stopped and a Stop during
  the move holds (item 36). Rationale: the engine takes a device only for the
  next stream it opens (`use_device` in `infrastructure/audio.py`).
  `tests/application/test_radio_playing.py::TestReconnecting`, `tests/ui/test_radio_output.py`
- **FR-R75** A station's right-click menu, in the grid, the favourites or the
  recently played, shall lead with Stop while that station connects or plays
  and with Play otherwise, each doing what the transport's button does
  (item 39). `tests/ui/test_radio_sidebar.py::TestMenus`
- **FR-R74** While no country has been chosen and no station's view is shown,
  the window shall show the world button and View > Countries disabled
  (item 37). `tests/ui/test_radio_flag_clicks.py::TestTheGlobe`,
  `tests/ui/test_radio_mode.py::test_the_menu_offers_what_radio_mode_can_do`,
  `tests/ui/test_radio_listening.py::TestTheView::test_a_station_started_fills_the_area`
- **FR-R76** While in Radio mode, the position bar shall draw no track's shape
  and say no track's play count. Both change at once on entering; on leaving,
  the library's are drawn again at once (item 41).
  `tests/ui/test_radio_shape.py`
- **FR-R77** Every packaged build shall ship each flag as lossless WebP holding
  exactly the pixels of its master scaled to the art size; the application
  shall find a flag in that form first, else as its PNG master (item 42).
  `tests/test_staging.py`, `tests/ui/test_flags.py`
- **FR-R49** Every packaged build shall carry `assets/flags/`, each picture
  scaled to the size album artwork is kept at (Oliver's ruling, item 23).
  `tests/test_staging.py`

## 15. A country's stations

Choosing a country, its stations, playing one and naming it along the foot
(item 24). The window's half is `RadioStations` (`ui/radio_stations.py`) over
`RadioService` (`application/radio_service.py`), which holds the player, the
directory and the logos. Every call waiting on the network runs through an
`ErrandRunner` (`ui/errand_worker.py`), never on the interface thread.

- **FR-R50** When a flag is chosen (a single click, a double click or Enter),
  the window shall hide the flags and ask the directory for that country's
  stations, most popular first, showing each as its logo with its name beneath
  at the art size. A hovered flag or station tile shall wear the ring; the
  station in hand, in the grid or the sidebar, shall keep it after the pointer
  leaves, one station at a time (item 38).
  `tests/ui/test_radio_stations.py::TestChoosingACountry`, `tests/ui/test_radio_flag_clicks.py`,
  `tests/ui/test_radio_in_hand.py`
- **FR-R51** When the station grid is scrolled to its end and the last page
  held `PAGE_SIZE` stations, the window shall ask for the next page and add it
  (item 25). `tests/ui/test_radio_stations.py::TestPaging`
- **FR-R52** If a country is chosen while another's search is in flight, then
  the window shall show only the stations of the country chosen last.
  `tests/ui/test_radio_stations.py::TestChoosingACountry::test_the_country_chosen_last_wins`
- **FR-R53** If the directory cannot be reached or holds no stations for the
  country, then the window shall say so along the foot.
  `tests/ui/test_radio_stations.py::TestChoosingACountry`
- **FR-R54** While a station's logo is not held, the window shall draw its
  fallback tile (FR-R37), then the logo once it is; fallback tiles follow the
  appearance. `tests/ui/test_radio_stations.py::TestLogos`
- **FR-R55** When a station is chosen (or Play is pressed with one in hand),
  the window shall start it off the interface thread, naming it as connecting
  along the foot until it plays. `tests/ui/test_radio_stations.py::TestPlaying`
- **FR-R56** If a station cannot be started, then the window shall say so
  along the foot with the reason it gave.
  `tests/ui/test_radio_stations.py::TestPlaying::test_a_refusal_is_said`
- **FR-R57** If Stop is pressed (or Player mode entered) while a station is
  connecting, then the station shall not be heard once it connects.
  `tests/ui/test_radio_stations.py::TestPlaying::test_a_stop_while_connecting_holds`
- **FR-R58** While a station plays, the foot shall name it, with what it says
  is playing when it says; it shall say when the station is reconnecting.
  `tests/ui/test_radio_words.py`

## 16. Favourites and recently played

Items 18 and 26 to 29. The sidebar is `StationSidebar`
(`ui/station_sidebar.py`); the window's half is `RadioFavourites`
(`ui/radio_favourites.py`) over `RadioLibrary` (`application/radio_library.py`),
held by `RadioService`. The library uses the window's own database connection,
so every call is made on the interface thread; SQLite refuses any other.

- **FR-R59** While Radio mode is in force, the window shall show a sidebar at
  its left holding Favourites above Recently played, each station as its logo
  and name, beside the flags, the stations and the station playing alike.
  `tests/ui/test_radio_sidebar.py::TestShown`
- **FR-R60** When Add to favourites is chosen on a station's right-click menu,
  among a country's stations or the recently played, the window shall keep it
  as a favourite, last in order; a station already kept offers Remove from
  favourites instead. `tests/ui/test_radio_sidebar.py::TestMenus`
- **FR-R61** When a station is dropped on the favourites, the window shall
  keep it as a favourite at the place it was dropped; a favourite dropped
  there moves to that place. `tests/domain/test_radio_library.py::TestPlaced`,
  `tests/ui/test_radio_sidebar.py::TestDropping`
- **FR-R62** When Rename is chosen on a favourite's right-click menu, the
  window shall let its name be edited in place, a blank name restoring the
  station's own; when Remove is chosen, it shall forget the favourite.
  `tests/ui/test_radio_sidebar.py::TestMenus`
- **FR-R63** When a station in the sidebar is chosen with Enter or a double
  click, the window shall play it (FR-R55); while the sidebar has the
  keyboard, its highlighted station is the one Play and Space start.
  `tests/ui/test_radio_sidebar.py::TestPlaying`
- **FR-R64** When a station starts, the window shall record the play and show
  the station first among the recently played; when it is stopped, replaced
  or the application quits, the window shall keep how long it played
  (FR-R32). A station falling silent by itself is counted until it is stopped
  or replaced. `tests/application/test_keeping_stations.py::TestHistory`,
  `tests/ui/test_radio_sidebar.py::TestRecording`
- **FR-R65** The sidebar shall draw each station's logo once held and its
  fallback tile until then (FR-R54), from the same logos the grid draws.
  `tests/ui/test_radio_sidebar.py::TestShown`

## 17. Filter for stations

Items 13 and 30 to 33. The rule is `StationFilter` (`domain/radio_filter.py`);
the dialog is `StationFilterDialog` (`ui/station_filter_dialog.py`); the
window's half is `RadioFiltering` (`ui/radio_filtering.py`). The lists come
from the directory through `RadioService.facets`, off the interface thread.

- **FR-R66** When Filter is chosen in Radio mode, the window shall fetch the
  language, genre and codec lists off the interface thread, then offer each
  with Any first and the minimum bitrate as `BITRATE_STEPS`, holding the filter
  in force, every name shown capitalised (item 46); Clear shall set every
  choice back to Any. `tests/ui/test_radio_filter.py::TestTheDialog`,
  `tests/domain/test_station_filter_rule.py`
- **FR-R67** When a filter is accepted, the window shall ask for the country
  shown again narrowed by it; it shall narrow every country chosen after it
  until it is cleared (item 33); pages that follow keep it.
  `tests/domain/test_station_filter_rule.py`, `tests/ui/test_radio_filter.py::TestNarrowing`
- **FR-R68** While a filter is on in Radio mode, the Filter button shall be
  held down with a tooltip naming what it asks for; Player mode's own filter
  shall be shown again, unchanged, on the way back. The amber pulse and the
  status line saying the library's filter hides what a search matched belong
  to Player mode's search: Radio mode's filter never starts them; entering
  Radio mode takes them away. `tests/ui/test_radio_filter.py::TestTheButton`
- **FR-R69** If no station of the country matches the filter, then the window
  shall say so along the foot, naming the filter.
  `tests/ui/test_radio_filter.py::TestNarrowing`
- **FR-R70** If the lists cannot be fetched, then the window shall say so
  along the foot and open no dialog. `tests/ui/test_radio_filter.py::TestTheDialog`

## 18. The station playing

Items 47 to 49. The words are `station_details` (`ui/station_words.py`); the
page is `StationView` (`ui/station_view.py`); the window's half is
`RadioListening` (`ui/radio_listening.py`).

- **FR-R78** While in Radio mode, the position bar shall draw no marker and
  take no seek; its clock shall say how long the station in hand has been
  heard, from the frames played: 1,323,000 frames at 44,100 Hz reads `0:30`.
  With no station heard it reads `0:00` (item 47).
  `tests/ui/test_radio_listening.py::TestTheClock`
- **FR-R79** When a station starts, the radio area shall show its view in
  place of the flags or the stations: its picture (the logo, else its initials
  tile) at `STATION_VIEW_PX` and its details. The globe shall show the flags;
  Stop shall show again what was shown before the station started. While a
  station plays, a click on the foot's line or Go to playing station shall
  bring the view back (item 48). A keyboard on the page the view replaces
  shall go to Stop, so Space stops the station; Stop shall give it back to the
  page shown again, so Space plays once more (item 10).
  `tests/ui/test_radio_listening.py::TestTheView`; `tests/ui/test_radio_stations.py::TestSpace`
- **FR-R80** The view shall say, one line each, leaving out any it has nothing
  for: the name; what is playing, as the foot words it; the country and the
  language; the genres; the codec and bitrate; the homepage, as a link opened
  in the browser. Names are capitalised (item 46). A station named Jazz FM in
  the United Kingdom, language `english`, genres `jazz` and `smooth jazz`, MP3
  at 128 kbps, playing `Some Artist - Night Train`, reads: `Jazz FM`,
  `Night Train, Some Artist`, `United Kingdom, English`, `Jazz, Smooth jazz`,
  `MP3, 128 kbps`, then its homepage (item 49).
  `tests/ui/test_station_words.py`, `tests/ui/test_radio_listening.py::TestTheView`
- **FR-R81** If a station's favicon is missing, cannot be fetched or is not
  worth showing (FR-R36), then the logo cache shall read its homepage over
  http or https through `station_stream.py` (no further than
  `HOMEPAGE_CAP_BYTES`) and try the pictures it names in turn, at most
  `MOST_TRIED`: touch icons, then icons, each largest stated first; then
  `/apple-touch-icon.png` and `/favicon.ico`; then `og:image` (item 50). The
  first worth showing is kept as FR-R36 keeps a favicon. A station where none
  is worth showing is recorded unfound and not asked about again; one an
  earlier release recorded refused has its homepage asked once, its favicon
  not again. A page whose head names an apple touch icon, an icon of 192
  pixels and one of 32, then `og:image`, is tried in that order.
  `tests/domain/test_station_icons.py`, `tests/infrastructure/test_logo_cache.py::TestTheHomepage`,
  `tests/infrastructure/test_station_stream.py::TestHomepages`
- **FR-R82** While Radio mode's area shows the station playing (FR-R79), the
  art size button and its menu entries shall be disabled, since the station is
  drawn at one size of its own. The flags, the stations, Stop, the globe and
  Player mode give it back; over the list it stays disabled as ever (Oliver's
  ruling). `tests/ui/test_radio_listening.py::TestTheSizeButton`
- **FR-R83** When the device a station plays on goes away, the station shall
  be disconnected and read as stopped, staying in hand and in view; the play
  button shall be offered for it and the status line shall say so. One press
  of Play shall connect it again wherever the output now is. Nothing shall
  start by itself when a device returns, as a library track's pause stands
  (FR-O15) (Oliver's ruling). The engine tells of the device going from the
  feeder the moment its write fails, before the system reports it, so no poll
  is needed. Rationale: a station still read as playing locked Play out, so
  replaying took a Stop (or the globe and back).
  `tests/application/test_radio_playing.py::TestALostDevice`, `tests/ui/test_radio_listening.py::TestALostDevice`,
  `tests/infrastructure/test_pausing_is_not_an_ending.py::TestADeviceThatFailsWhilePlaying`,
  `tests/ui/test_output_composition.py::test_the_device_going_reaches_the_window`,
  plus the unplug repeated on a build carrying the change.
- **FR-R84** When the default moves between two devices both already listed
  (`OUTPUTS.md` FR-O24), a station on the default shall fall silent at once;
  if the device left has gone it shall be let go of as in FR-R83, else
  connected again on the new default (FR-R73). The library shall act only on
  a stream it opened, never on a station's: a station that ends is reported,
  with no song started. Rationale: held, no write fails,
  so the engine never says the device went; judged by the engine's state
  alone, a queued track was opened over the station.
  `tests/ui/test_a_station_while_the_output_settles.py`,
  `tests/application/test_radio_playing.py::TestHolding`
