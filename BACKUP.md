# Backing up the library and restoring it

Copying what Stellody knows about a library to a folder the listener chooses,
then putting it back. EARS requirements, each naming its test; all are Must.

## 1. Scope and background

The database holds what a rescan cannot recover (edits, overrides, ratings,
listening, settings, taste profiles, Radio mode's favourites and recent plays);
beside it sit costly JSON files. Two File menu commands run over `Backups`
(`application/backing_up.py`); `backup_file.py` writes and reads a backup and
`staged_restore.py` completes a restore at the next start. Nothing connects
outward.

**In:** one dated zip; a manifest of format and per-file schema; schema numbers
on every carried file; a safety backup before every restore; a restart to take
it up; a missing music folder reported afterwards.

**Out:** scheduled backups or pruning; the music; the `artwork`, `shapes` and
`radio-logos` caches (rebuilt or fetched again); the logs; partial restore or
merging (FR-B25); encryption; cloud sync; rewriting the restored music folder
(FR-B32); backups with newer schemas (FR-B29); a schema-bump guard over the
JSON owners (FR-B18).

**What the design rests on:**

- The database runs in WAL mode (`JOURNAL_MODE` in `store.py`), so a file copy
  can miss the WAL.
- The catalogue memory is written whole only at quit and the genre cache only
  after a discovery run; answers between live in their `.record` journals. A
  journal copied mid-append may end in a torn line, which the reader skips
  (A-01, `tests/infrastructure/test_journal.py::test_a_half_written_last_line_costs_only_that_line`).
- Windows will not replace a file held open, so the live database cannot be
  swapped under the running store. A packaged build can relaunch itself (A-02).
- A backup is as unencrypted as the data folder.

| Term | Meaning |
|---|---|
| Backed-up set | The files of DATA-B01; nothing else. |
| Backup format | The numbered layout of zip and manifest, apart from file schemas. |
| Schema number | A whole number naming a file's shape; its owner fixes the newest it writes and the oldest it reads. |
| Safety backup | The backup FR-B20 writes before a restore. |
| Remembered folder | The last backup's folder, kept in settings. |
| Staged restore | A verified backup unpacked in the data folder, awaiting the next start. |

## 2. Requirements

### 2.1 Backing up

- **FR-B01** The File menu shall carry "Back up library..." directly below
  Rescan (Oliver's ruling).
  `tests/ui/test_backup_menu.py::test_back_up_sits_below_rescan`
- **FR-B02** When it is chosen, Stellody shall ask for a folder before writing
  anything. `tests/ui/test_backup_menu.py::test_cancelling_the_folder_writes_nothing`
- **FR-B03** When a folder is chosen, the backup service shall write into it one
  zip, `stellody-backup-YYYY-MM-DD-HHMM.zip`, holding the set and a manifest
  (Oliver's ruling).
  `tests/domain/test_backups.py::TestNaming::test_the_zip_is_named_by_the_minute`,
  `tests/application/test_restoring.py::test_a_backup_is_written_under_a_dated_name`
- **FR-B04** If that name is taken, then a counter is added to the new name.
  `tests/domain/test_backups.py::TestNaming::test_a_taken_name_gains_a_counter`
- **FR-B05** While no folder is remembered, the folder dialog shall open on
  Downloads (Oliver's ruling).
  `tests/ui/test_backup_menu.py::test_the_first_backup_opens_on_downloads`
- **FR-B06** When a backup is written, its folder is remembered and the next
  backup or restore dialog opens there (Oliver's ruling).
  `tests/ui/test_backup_menu.py::test_the_next_backup_opens_where_the_last_went`
- **FR-B07** If the remembered folder has gone, then the dialog opens on
  Downloads. `tests/ui/test_backup_menu.py::test_a_vanished_folder_falls_back_to_downloads`
- **FR-B08** The database is copied with SQLite's online backup, never as a
  file. `tests/infrastructure/test_backup_file.py::test_a_write_still_in_the_wal_is_carried`
- **FR-B09** Every DATA-B01 file present is carried; an absent one is left out
  of zip and manifest, so a restore reproduces its absence.
  `tests/infrastructure/test_backup_file.py::test_a_missing_file_is_left_out`
- **FR-B10** Nothing DATA-B01 does not name is carried.
  `tests/infrastructure/test_backup_file.py::test_caches_and_logs_stay_behind`
- **FR-B11** When a backup is written, Stellody shall say so, naming its full
  path. `tests/ui/test_backup_menu.py::test_a_finished_backup_names_its_file`
- **FR-B12** If writing fails, then any partial zip is removed and Stellody says
  what failed, naming the folder.
  `tests/infrastructure/test_backup_file.py::test_a_failed_write_leaves_nothing`,
  `tests/ui/test_backup_menu.py::test_a_failed_backup_says_why`
- **FR-B13** While a backup is written (off the window's thread), playback has
  no audible gap and the window keeps answering. By hand in a real build, plus
  `tests/ui/test_backup_menu.py::test_the_backup_runs_off_the_window_thread`
- **FR-B35** While a backup is written, a chosen backup verified or the library
  saved before a restore, Stellody shall show it is working, naming which
  (Oliver's ruling). `tests/ui/test_backup_menu.py::test_a_running_backup_is_shown`
- **FR-B36** While any FR-B35 errand runs, both File menu commands are
  disabled. `tests/ui/test_backup_menu.py::test_both_commands_wait_for_the_running_one`

### 2.2 The manifest and schemas

- **FR-B14** Every zip shall hold `manifest.json` naming the backup format, the
  writing Stellody's version, the time written and each file's name, schema
  number and SHA-256 checksum (Oliver's ruling).
  `tests/infrastructure/test_backup_file.py::test_the_manifest_names_every_file`
- **FR-B15** The store keeps the database's schema number in `PRAGMA
  user_version`. `tests/infrastructure/test_schema_numbers.py::test_the_database_carries_its_number`
- **FR-B16** When the store opens a database at `user_version` 0, it applies
  every step of `STEPS` in `database_schema.py`, then records the number. Every
  step runs on every open, so a mismatched number and shape are repaired.
  `tests/infrastructure/test_schema_numbers.py::test_an_unnumbered_library_is_brought_up`
- **FR-B17** Each owner of a DATA-B01 JSON file declares every upgrade step it
  has added; the file's schema range is derived from them, starting at the first
  schema.
  `tests/domain/test_backups.py::TestUpgrading::test_a_range_starts_at_the_first_schema_whatever_was_added`,
  `tests/domain/test_backups.py::TestUpgrading::test_an_owner_with_no_steps_reads_only_its_first_schema`,
  `tests/infrastructure/test_schema_numbers.py::test_every_owner_declares_its_range`
- **FR-B18** The structural suite fails when the database's creating statements
  change while its schema number does not. The JSON equivalent is Won't: their
  shapes are code, not one text.
  `tests/structural/test_schema_bumps.py::test_a_changed_shape_needs_a_new_number`

### 2.3 Restoring

- **FR-B19** The File menu shall carry "Restore from backup..." directly below
  "Back up library...". `tests/ui/test_backup_menu.py::test_restore_sits_below_back_up`
- **FR-B20** When a restore is confirmed, the restore service first writes
  `stellody-before-restore-YYYY-MM-DD-HHMM.zip` of the current set into the
  remembered folder, else Downloads (Oliver's ruling).
  `tests/application/test_restoring.py::test_the_safety_backup_comes_first`
- **FR-B21** If the safety backup fails, then nothing changes and Stellody says
  why, naming the folder.
  `tests/application/test_restoring.py::test_a_failed_safety_backup_stops_the_restore`
- **FR-B22** When a backup is chosen and verified, a modal dialog asks for
  confirmation, naming its file and date and that the current library will be
  replaced. `tests/ui/test_backup_menu.py::test_cancelling_the_restore_changes_nothing`
- **FR-B23** When the safety backup is written, Stellody stages the restore,
  then quits and starts again (Oliver's ruling).
  `tests/ui/test_backup_menu.py::test_a_confirmed_restore_stages_then_starts_again`,
  `tests/infrastructure/test_detached.py::test_starting_again_names_the_program_and_its_folder`,
  plus by hand in a packaged build.
- **FR-B24** When Stellody starts with a staged restore, it puts the staged set
  in place before opening the library, then removes the staging, so the restore
  does not depend on the relaunch.
  `tests/infrastructure/test_staged_restore.py::test_the_next_start_completes_it`
- **FR-B25** Every DATA-B01 file the backup lacks is removed when it is put in
  place. `tests/infrastructure/test_staged_restore.py::test_a_file_the_backup_lacks_is_removed`
- **FR-B26** The old `-wal` and `-shm` files are removed before the database is
  put in place. `tests/infrastructure/test_staged_restore.py::test_an_old_wal_is_not_replayed`

### 2.4 Whether a backup can be restored

- **FR-B27** A chosen backup's manifest, checksums and schemas are checked
  before FR-B22 asks.
  `tests/application/test_restoring.py::test_verification_comes_before_confirmation`
- **FR-B28** If a chosen file is not a zip, has no readable manifest, lacks a
  listed file or fails a checksum, then it is refused, naming the file and
  fault. `tests/infrastructure/test_backup_file.py::TestReading::test_a_changed_byte_is_refused`
- **FR-B29** If any file's schema is above the newest its owner writes (or the
  format is newer than known), then the whole backup is refused, naming the
  file, its schema and the newest understood. Decided by schema, never app
  version (Oliver's ruling).
  `tests/application/test_restoring.py::test_a_newer_schema_is_refused`
- **FR-B30** A readable schema below the newest is accepted: a JSON file is
  upgraded as it is staged, the database by the store as it opens (Oliver's
  ruling).
  `tests/infrastructure/test_staged_restore.py::test_an_older_database_is_brought_up`,
  `tests/infrastructure/test_old_backups.py::test_a_file_from_before_a_change_is_brought_up_as_it_is_staged`,
  `tests/domain/test_backups.py::TestUpgrading`
- **FR-B31** If a file's schema is below its owner's oldest readable, then the
  whole backup is refused, naming the file, its schema and the oldest read.
  `tests/domain/test_backups.py::TestJudging::test_a_schema_too_old_is_refused`
- **FR-B37** The suite fails when any DATA-B01 file cannot be read at its first
  numbered schema: zero for the database, the first schema for JSON (Oliver's
  ruling).
  `tests/infrastructure/test_old_backups.py::test_no_owner_stops_reading_a_shape_it_once_wrote`
- **FR-B38** Backups of every format from the first to the newest are read.
  `tests/infrastructure/test_old_backups.py::test_a_format_one_backup_of_an_unnumbered_library_restores`

### 2.5 After a restore

- **FR-B32** When Stellody starts after a restore whose music folder does not
  exist, it names the folder as missing and offers to choose one (Oliver's
  ruling). `tests/ui/test_after_restore.py::test_a_missing_folder_is_named`
- **FR-B33** When Stellody starts after a restore, it reports it complete,
  naming the backup restored and the safety backup.
  `tests/ui/test_after_restore.py::test_the_restore_is_reported`
- **FR-B34** If a staged restore fails part way, then the set moved aside is put
  back and Stellody says what failed, naming the safety backup.
  `tests/infrastructure/test_staged_restore.py::test_a_failure_part_way_is_undone`,
  `tests/ui/test_after_restore.py::test_a_failure_part_way_is_said`

### 2.6 Non-functional

- **NFR-B01** A set of at most 260 MB backs up within 5 seconds on the
  reference machine: a regression guard, not a promise (FR-B13, FR-B35 and
  FR-B36 cover slower machines). Timed over a copy of Oliver's real library,
  padded to the bound.
- **NFR-B02** `application/backing_up.py` and `domain/backups.py` hold 100%
  branch coverage under the gate; the infrastructure modules are held by each
  requirement's tests.

## 3. Data

**DATA-B01 The backed-up set**

| File | Owner | Holds |
|---|---|---|
| `library.sqlite3` | `store.py` | The library with its edits, listening and settings; Radio mode's favourites, recent plays and station records |
| `catalogue-memory.json` | `catalogue_memory.py` | Catalogue answers |
| `catalogue-memory.record` | `catalogue_memory.py` | Answers since the last write |
| `discovered.json` | `discovery_file.py` | The last discovery answer |
| `candidate-genres-2.json` | `discovery_file.py` | Candidate genres |
| `candidate-genres-2.record` | `discovery_file.py` | Answers since the last write |
| `shops.json` | `shop_file.py` | The shop list |

A journal's schema derives from its own steps (`JOURNAL_UPGRADES`,
`CACHE_JOURNAL_UPGRADES`). A cache named by a rule's number is renamed when the
rule changes; a restore skips an old name it does not list.
