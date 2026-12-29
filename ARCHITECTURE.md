# Architecture

The rules the structure keeps and why. Requirements live in the
specifications (`DISCOVERY.md`, `SHOPS.md`, `OUTPUTS.md`, `FORMATS.md`,
`BACKUP.md`, `RADIO.md`); product trade-offs in
[`DECISIONS-TRADEOFFS.md`](DECISIONS-TRADEOFFS.md); detail in each module's
docstring. A constant is named here rather than quoted, so its value has one
home.

## Invariants

Each names the test that enforces it; a new guard is proved by planting a
violation and reading the exit code ([`TESTING.md`](TESTING.md)).

| # | Invariant | Enforced by |
|---|---|---|
| 1 | Stellody never writes tags back into a music file: every module importing a tag library (mutagen, soundfile, taglib or PyAV) is scanned for `save`, `delete`, `add_tags` or `add_picture`. | `tests/structural/test_readonly.py::test_tag_writing_is_unreachable_from_every_tag_reading_module` |
| 2 | Only the modules owning Stellody's own state write to disk; nothing on the scanning or probing path writes. Elsewhere the test refuses `open` with a literal write mode, `os` and `shutil` calls spelled `module.function(...)` and path methods such as `write_text` and `unlink`; a write spelled another way is not seen. | `tests/structural/test_readonly.py::test_only_state_owning_modules_write_to_disk` |
| 3 | Layers never import upward; UI and Infrastructure both depend inward, never on each other. | `tests/structural/test_layers.py::test_layers_never_import_upward` |
| 4 | No Qt, tag library or audio library below the infrastructure layer. | `tests/structural/test_layers.py::test_domain_and_application_are_framework_free` |
| 5 | The domain touches no filesystem, network or scheduler. | `tests/structural/test_layers.py::test_domain_has_no_side_effects` |
| 6 | Time enters the domain as an argument, never looked up. | `tests/structural/test_layers.py::test_domain_never_reads_the_clock` |
| 7 | No module exceeds `LINE_CAP` lines, bar the build scripts the test names and the directories `tests/structural/conftest.py` names as not ours. | `tests/structural/test_loc.py::test_no_module_exceeds_the_line_cap` |
| 8 | No module sits in the danger band above `DANGER_BAND_FLOOR`; one that reaches it is reduced to `COMFORTABLE_TARGET` or below. | `tests/structural/test_loc.py::test_no_module_sits_in_the_danger_band` |
| 9 | Formatting and linting are current, as assertions. | `tests/structural/test_style.py` |
| 10 | A ring belongs to every control and to no container. No item or text view wears one round itself (a row may: the results list's current row, the cover chooser's picked tile, the station in hand in Radio mode); no pane joins the focus chain; every other Tab stop shows a ring. A checkbox is always the ringed subclass. | `tests/ui/test_focus_rings.py`, `tests/ui/test_every_stop_paints_a_ring.py`, `tests/structural/test_rings.py`, `tests/structural/test_focus_ring_selectors.py` |
| 11 | A read-only page is never focused by a click nor what a dialog opens on; it is a stop only while it overflows. | `tests/ui/test_reading_panes.py`, `tests/ui/test_dialog_first_stop.py` |
| 12 | Exactly six modules may hold the machinery to open a connection; the cover search, radio directory and station stream are reached only through what the composition root hands over. Nothing on the scanning or drawing path reaches the network; playback reaches it only through the station stream (Oliver's ruling, `RADIO.md`). Only three modules may import PyAV; only the station stream hands it an address. | `tests/structural/test_offline.py::test_only_the_permitted_modules_can_reach_the_network`, `tests/structural/test_offline.py::test_the_search_is_reached_only_through_its_port`, `tests/structural/test_offline.py::test_only_the_named_modules_can_reach_pyav` |
| 13 | No control says what it does has not been built. | `tests/ui/test_unbuilt_words.py` |
| 14 | `installer/` reads from `stellody`; nothing under `stellody/` imports `installer`. | `tests/structural/test_layers.py::test_the_application_never_imports_the_setup_program` |
| 15 | The product name is written once, as `APP_NAME`. | `tests/structural/test_one_name.py::test_the_product_name_is_written_in_one_place` |
| 16 | No shipped or written file carries a dash-like character other than the hyphen-minus. | `tests/structural/test_no_dashes.py::test_no_file_carries_a_dash_like_character` |
| 17 | The discovery user agent is the product name, the version and one fixed contact address alone. | `tests/structural/test_user_agent.py` |
| 18 | Everything discovery keeps is under Stellody's data directory, each place named through `paths.py`. | `tests/structural/test_discovery_paths.py` |
| 19 | No test holds network machinery, bar the named few that open nothing beyond this machine. | `tests/structural/test_offline.py::test_no_test_holds_the_machinery_to_reach_the_network` |
| 20 | Every runtime pin in `requirements.txt` is the version installed. | `tests/structural/test_environment.py::test_every_pin_is_the_version_installed` |
| 21 | No audio file of a fixture-proved format sits in the tree. | `tests/structural/test_no_committed_audio.py::test_no_fixture_audio_is_committed` |
| 22 | `HALF` is defined in `stellody/ui/theme.py` alone. | `tests/structural/test_half_has_one_home.py::test_half_is_defined_only_in_the_theme` |

**Invariants 1 and 2 are why the project exists.** Stellody describes a
damaged tag; it never repairs one.

**Invariant 12's six modules** are `cover_search.py`, `update_source.py`,
`fetching.py` (every catalogue request), `radio_browser.py` (the directory and
the DNS record naming its mirrors), `station_stream.py` (a station's stream,
logo and homepage) and `instance.py` (the second-launch pipe or socket file).
The catalogue clients and `live_reader.py` hold no socket; each is handed what
it needs. Dotted imports are matched in full, since every window imports
`PySide6` while only `PySide6.QtNetwork` reaches out.

**Every client is held to named hosts, bar a station's own.** `reach.py` holds
them and a redirect elsewhere is refused (`PinnedRedirects`, `Fetcher`;
`tests/infrastructure/test_redirects.py`). A station is wherever its
broadcaster serves it, so `station_stream.py` is held to http and https instead
(Oliver's ruling, `RADIO.md` section 9). The update check sends a fixed URL, an
Accept header and a user agent naming the product alone
(`tests/infrastructure/test_update_source.py`).

**A library database that will not open is set aside, never refused.**
`opening.py` moves it aside with its WAL and shared memory file, opens a fresh
one and the window says where the old file went
(`tests/infrastructure/test_opening.py`).

## Layers

```
UI  ->  Application  ->  Domain  <-  Infrastructure
```

| Layer | Contains | May import |
|---|---|---|
| `domain` | Values and rules: frozen dataclasses, pure functions. | The standard library, minus side effects. |
| `application` | Ports as Protocols, plus use cases. | `domain`, the standard library. |
| `infrastructure` | SQLite, mutagen, soundfile, PyAV, sounddevice, Qt's device list, image codecs and network stack, Windows' endpoints and session volume over COM, the filesystem. | `domain`, `application`, `shared`. |
| `ui` | PySide6 widgets, models and dialogs; colours in `palette.py`, the stylesheet in `theme.py`. | `domain`, `application`, `shared`. |
| `shared` | Identity (name, version from `VERSION`, donation address), asset resolution, the start-hidden flag. | The standard library. |

The composition root is two modules (Oliver's ruling): `composition.py` wires
infrastructure to the UI; `launch.py` runs it from the single-instance claim to
the store closing. Constructor injection throughout; no container or service
locator. Two collaborators are set rather than injected, because the window
does not exist when they are built: `Transport.report_plays_to` and the device
lister handed over through `start_choosing_outputs`.

## The setup program

`installer/` is a second PySide6 application, compiled around the payload
`buildexe.py` produces; invariant 14 holds the direction. `route.py` reads the
machine once and picks install, update, downgrade, manage or uninstall;
`actions.py` and `registry.py` write everything per user (`%LOCALAPPDATA%`
and `HKCU`), so no administrator rights are asked for.

**Setup never opens the library database**, since it runs just after ending
the application by force. It leaves notes the next start acts on:
`switch_reset.py` after an install or reinstall and `window_reset.py` (open
maximised on setup's screen) after an install, repair or reinstall.

## The central abstraction

**A track is a slice of a file:** `TrackSource(path, start_frame, end_frame)`.
A cue track and a whole file are one value, so the queue, transport, shuffle,
meter, grid and album pane never ask which they hold.

**Two readers satisfy it.** `open_source` in `decode.py` chooses by suffix and
is the only place that knows there are two: `SourceReader` for what libsndfile
addresses by frame, `PacketReader` for `PACKET_SUFFIXES`, counting packet
timestamps back into frames.

**The picture follows the sound.** `video.py` keeps no clock; it asks the
transport's position and hands back the frame due, so the streams cannot
drift.

PyAV loads at launch, since the composition root imports `station_stream.py`
(Oliver's ruling; not to be deferred). Platform output modules are reached only
when asked.

## The library

**Folders group; tags name and join.** Sibling folders differing only by a disc
marker merge; folders whose most common album and album artist agree are folded
by `fold_by_tags`. Folding never splits a folder.

**Where tags contradict something physical, the physical thing wins:** a
colliding track number yields to the file name's leading number, a
`DISCNUMBER` to a `(Disc 2)` folder, a duplicated title to the file name. Every
fallback is a `LibraryIssue` shown in the health view, each file reported once
per field.

**Album order** is artist, year, title; a compilation by title, then year
(`AlbumIdentity.sort_key`, the one ordering). A leading article is set aside,
every compilation spelling files as Various Artists and digit runs compare by
value.

**Corrections are three layers:** raw tags, the automatic rules, then what has
been accepted. The store holds raw tags; `assemble_albums` applies
`overrides.py`, so a load and a scan get it from one place. An override is keyed
by `AlbumIdentity.handle` plus a source address, so it survives a rename or
re-rip. Two albums that resolve alike are one album, sharing cover, rating and
corrections: a stated price. The handle's digest is pinned by a test, since
moving it would empty every library's ratings. An unreadable override is
skipped, never raised.

**Stated values are keyed by folder and laid on before folding**
(`stated_over`), since the handle digests the very fields being stated.

**A lossy copy of an album held lossless is dropped** only where a lossless file
claims the same disc and track and runs the same length within
`SAME_RECORDING_MS`.

**Scanning.** A folder is reused unopened only when every file's size and time
is unchanged and its record carries the current `records.DERIVATION`, so a
corrected rule reaches the whole library on the next scan. Missing files are
flagged, never deleted. A scan whose music folder is not there raises
`LibraryUnreachableError` and changes nothing. A scan and a load assemble from
the same store the same way, since the window compares one against the other.

**Probing.** All tag reading is in `probe.py`, over five shapes (FLAC and Ogg,
ID3, MP4, ASF, APEv2). What a format does not state reads as absent: no stated
depth is nought, so `is_bit_perfect` is false for any lossy source and
exclusive mode declines up front with `NO_STATED_DEPTH`. `LOSSY_FAMILIES` names
the lossy codecs. `tests/infrastructure/test_scanning_formats.py` scans real
files of every format end to end, because unit tests on each side can pass
while disagreeing. `UNPLAYABLE_SUFFIXES` names audio recognised but not played,
so nothing is silently absent.

**A finished scan reports what arrived and left** (`changes.py`), compared
against what the window was showing. The report is measured on a detached
`QTextDocument`. A modal report hangs a test that completes a scan, so such
tests patch `ScanSummaryDialog.exec`.

## Searching and the filter

**No index; FTS5 is deliberately unused.** An index would hold raw rather than
resolved text and be empty for reused folders; a pass over the normalised
library is cheap. An album is kept whole.

**A match the filter hides is said.** `matches` in `domain/searching.py` is the
one rule; `narrowed` uses it and `hidden` counts what the filter took away. The
status bar says so and the Filter button pulses `PULSES` times in the palette's
`warning` colour, when matches first go missing and again on Return; entering
Radio mode clears both (`quiet_hidden`).
`tests/domain/test_searching.py::TestHidden`,
`tests/ui/test_filtering_by_genre.py::TestSayingWhatTheFilterHides`.

**The genre catalogue is a settled list**, spelled as Discogs spells it
(`genres.py`); `ALIASES` maps tag and MusicBrainz spellings onto it and no key
is a catalogue name. MusicBrainz genres are weighed first (`believed`: under
`FEWEST_VOTES` dropped unless none reaches it, then any under `LEADING_SHARE`
of the leader). The filter is pure (`narrowing.py`), runs before the phrase and
widens with each tick (any, not all; Oliver's ruling).

## Ratings, plays and the playing mark

Ratings and counts hang on a handle (album identity plus disc and track,
digested), never an object or path. Reaching the end is a play; only the
transport can tell an ending from a skip, so it reports the play with the album.
Stars are drawn by the one `RowCover` delegate, so no row carries a widget. The
playing track is marked by handle (`playing_mark.py`), so the mark survives a
reload; Go to playing album carries the view there and says so where the search
or filter hides it.

## Playback

**The seam is crossed inside the engine, by the feeder thread:** the next
source opens while the current one plays and the feeder reads straight on; the
transport learns afterwards (`following.py`). A follower is lined up only where
the open stream can carry it.

**Where a queue move lands is pure** (`domain/moving.py`); randomness enters as
an argument. Repeat-one answers only an ending.

**A pause is not an ending.** A write failing while the resume is clear drops
the block and waits; the transport does not advance while held.

**A track that will not open is raised, never left as silence:** `DecodeError`
and `OutputUnavailableError` are both `PlaybackError`, caught in the one place
that can give the device back.

**The equalizer** designs coefficients in the domain (Audio EQ Cookbook) and
filters in one pass in `filtering.py`. A flat curve hands the block back
untouched, keeping an exclusive stream bit perfect; a lift is applied as set,
with a peak limiter after the filters catching any moment it would take past
full scale (`tests/infrastructure/test_filtering.py`).

**The visualiser runs after the write**, so it can never delay a block or alter
a sample (`tests/infrastructure/test_watching_the_output.py`); it measures after
the equalizer and before the volume. Ten styles (`Visualisation`) draw one
measurement.

## Reaching the sound device

[`OUTPUTS.md`](OUTPUTS.md) specifies the behaviour.

**One class touches a device; PortAudio is what it speaks to.** `portaudio.py`
is the substrate, specialised by `wasapi.py` and `coreaudio.py`; `output.py`
switches on `sys.platform`.

**The listener chooses the mode; the strip shows what the device answered**
(`ui/stream_words.py`, read off `PlaybackPort.report`). The exclusive switch is
offered only for a song the device can take (Oliver's ruling, `follow_song`).

**Bit perfect is earned:** the stream as opened, with volume at unity and no
equalizer sections (`SoundSettings.bit_perfect`;
`tests/ui/test_bit_perfect_is_earned.py`).

**The route past the mixer differs per platform.** Windows uses WASAPI exclusive
mode. macOS has no hog mode reachable through PortAudio, so `coreaudio.py` runs
the device at the track's rate and refuses a converting stream; another
application can still be mixed in, which Windows exclusive mode prevents.
Linux is ruled out (Oliver's ruling).

**One change to the stream at a time.** Retaking PortAudio's list frees every
stream it holds, so it must never run beside a stream being closed on another
thread. `WasapiPlayback` holds one re-entrant lock across every open, start,
stop and close; its `exclusive_rates` takes the lock only if free and answers
unknown otherwise, which stands nothing down. The window asks only on events
(`Switches.device_changed`) or a different song loading, never on the
transport's tick (OUTPUTS.md FR-O22).
`tests/infrastructure/test_device_relisting.py`,
`tests/ui/test_exclusive_follows_the_device.py::test_the_device_is_asked_on_events_never_on_the_tick`.

**Following the device.** On Windows `endpoint_watch.py` is called by Windows
as the outputs change; elsewhere Qt reports it. `output_devices.py` reports a
move only when the default's identity changes; `application/output_following.py`
decides whether the track moves or holds. Where it is not yet clear whether the
old device is leaving, the music is held for `SETTLE_MS` until it is
(`OUTPUTS.md` FR-O24). A device switched off fails the write first; the
feeder marks the session interrupted rather than ended and tells the window at
once through `when_interrupted`, carried to the interface thread by the
window's `device_lost` signal.

**Choosing the output.** `OutputChoice` is an identity plus the system's name
(empty is System default). On Windows identity comes from the endpoint
enumeration over COM, matched by position among namesakes; elsewhere from Qt;
on Linux a device is reached through PortAudio's `pulse` device with
`PULSE_SINK`. Windows' own per-program volume is read, never set (FR-O21).

**Underruns** are watched from the room in the buffer (`dropouts.py`;
PortAudio's flag is blind on shared WASAPI) and written to the diary.

## Discovery

[`DISCOVERY.md`](DISCOVERY.md) and [`SHOPS.md`](SHOPS.md) specify it. The
domain holds the pure rules (what is missing, series, matching, estimating,
taste); `Discovery.run` drives the staged run over the ports in
`discovery_ports.py`. Every catalogue client asks through `fetching.py`, one
`QNetworkAccessManager` per asking thread so a request in flight can be killed,
behind one MusicBrainz gate
(`tests/ui/test_discovery_composition.py::test_everything_asking_musicbrainz_waits_at_one_gate`).
One `FileCatalogueMemory` is read once a session and written whole at quit. A
completed run is written to one file recording what was asked beside what was
found. A stopped run is abandoned rather than waited for, except at quit.

## Radio mode

[`RADIO.md`](RADIO.md) specifies it. The library and Radio mode are two pages
of one stack, so leaving the library touches nothing in it; the mode is never
saved. `RadioDirectory`, `RadioPlayer` and `RadioLibrary` sit behind
`RadioService`.

**A station plays through the library's own chain**, shared only: the
equalizer, volume, meter and chosen device. One chain plays one source, so
switching mode stops the other's sound. A station follows a move of the output
by connecting again, uncounted (`ui/radio_output.py`); the transport acts only
on a stream it opened itself. A station is heard, never paused: Play stays
locked out while it plays (FR-R46) and a station whose device has gone is
stopped, ready to play again (FR-R83).

**Every wait on the network runs off the interface thread**, through an
`ErrandRunner`. A quit while one runs leaves without unwinding (`left_with` in
`unwinding.py`), since a thread destroyed while running ends the process.

## Work off the interface thread

**A worker lives exactly as long as its thread.** A runner that lets go of a
thread before it ends hands it to a `ThreadKeeper` with its worker; one that
waits drops the worker only once the wait is over. A worker freed while its
thread could still start it faulted the process (`thread_keeper.py`;
`tests/ui/test_workers_outlive_their_threads.py`).

**The main thread's network manager belongs to the application.** Every other
thread's is deleted by that thread as it finishes, never closed from Python:
closing it from the interface thread waited, holding the GIL, on Qt's own HTTP
thread, which needed the GIL in turn (`per_thread.py`;
`tests/infrastructure/test_a_fetcher_on_the_main_thread.py`,
`tests/infrastructure/test_fetching_threads.py`,
`tests/infrastructure/test_a_fetcher_shared_between_runs.py`).

## Covers and the update check

**Cover search: nothing found, refused and unreached are three answers.** A
search never answered says so rather than claiming there is no art; a 404
listing is an answer. A passing failure is asked again up to its
`*_ATTEMPTS`; a read is taken in slices of `SLICE_S`, below the quit wait
`WAIT_MS`.

**The update check has three answers:** newer, newest, unreachable. A scheduled
check speaks only when there is something to offer; one asked for always
answers. An unreadable version is not newer. An answer whose controller has
gone is dropped. The launch check and the daily one are both timers the
controller owns, stopped when the window leaves, so no check asks after it
(`tests/ui/test_update_check_after_close.py`).

## Backing up and restoring

[`BACKUP.md`](BACKUP.md) specifies it. **Every file carries a numbered shape:**
the database in `PRAGMA user_version`, each JSON owner through its declared
steps; `tests/structural/test_schema_bumps.py` fingerprints the database shape
per number and an old backup always restores (Oliver's ruling). Two files are
written outside Stellody's directory, each where the listener chose: a backup
and favourites exported as M3U, both written under a temporary name and moved
into place. **A restore completes at the next start**, before the store opens,
swapping by renames and moving the old set back on failure.

## Shipping

How each platform builds is in [`DEVELOPMENT.md`](DEVELOPMENT.md#building).
What ships is trimmed in one place (`stage_assets`), never touching the masters.
The setup program carries none of the application: its build does not follow
`SETUP_UNFOLLOWED` (`tests/test_build_options.py`). The Flatpak is granted the
home directory and removable media read only, putting the sandbox behind
invariants 1 and 2.

## The window and the keyboard

- **Scale.** `INTERFACE_SCALE` is set before the application is built; a window
  that does not fit is maximised on its title bar's screen.
- **Menus.** Every picture button bar volume and donate is mirrored on the menu
  bar (Oliver's ruling); `tests/ui/test_menu_sweep.py` asserts the table is the
  bar.
- **The grid** glides to where Qt would have jumped; the album pane keeps the
  grid half the page.
- **Reading panes read themselves, then yield at once** (`AutoScroller`; pace
  named in the module).
- **Space chooses a row exactly as Enter does** (`SpaceChooses`); in Radio mode
  the window spends Space first, playing or stopping the station in hand
  (FR-R47).
- **The guide** is drawn with the controls' own pictures; `tests/ui/test_guide.py`
  sweeps every resource getter, so an unexplained control fails.

## Coverage

The gate, its layers and why are in [`TESTING.md`](TESTING.md#coverage).
