# Formats proved by a fixture rather than by a file somebody owns

`.wma`, `.wv` and `.aac` need no new decoder: the FFmpeg inside PyAV decodes
them, mutagen reads the WMA and WavPack tags (a raw AAC stream carries none)
and the packet reader addresses them by frame. EARS requirements, each naming
its test; all are Must.

## 1. The evidence standard and scope

A format may be claimed where a test proves the whole path: a fixture encoded
at test time, walked, probed, assembled and decoded back (Oliver's ruling).
That proves the pipeline handles what FFmpeg writes, not what other encoders
write; tags are where those differ. "Supported" means decoded with whatever
tags the file carries read, proved by test, not verified against files in the
wild (NFR-F-HONEST-001).

**In:** the three suffixes, their tags, the bit-depth honesty rule extended to
them, fixtures generated in the suite.

**Out:**

- **Monkey's Audio, Musepack, DSD and TAK.** FFmpeg decodes them and mutagen
  reads their tags but FFmpeg encodes none, so no fixture can meet the
  standard. Reported (FR-F08); each reopens once a fixture can be made or a
  real file is measured.
- **CAF.** mutagen reads nothing from it, so it would scan as an untitled album.
- **`.m4b`** (Oliver's ruling). An audiobook is not music; a chaptered one
  would arrive as one enormous track.
- **`.tta`.** mutagen states no channel count, so the probe would have to invent
  one.
- **Writing any of these.** Only the suite writes fixtures, to a temporary
  directory (invariants 1 and 2).

Constraints: **C-F01** no new dependency and no growth in the packaged build;
**C-F02** no music file is written except the suite's fixtures; **C-F03** a
format is claimed only where a test proves the whole path; **C-F04** the
layering, line cap and coverage gate hold.

Measured facts the requirements rest on:

| # | Fact |
|---|---|
| A-F01 | The bundled FFmpeg decodes wmav1, wmav2, wmapro, wmalossless, wavpack and aac; it encodes all but wmapro and wmalossless. |
| A-F02 | mutagen reads ASF and WavPack tags; it opens raw AAC but reads no tags. It states no depth for WMA or raw AAC; a WavPack fixture written as `s16p` reports 16. |
| A-F03 | A listener with WMA files wants them in the library rather than reported (Oliver's ruling). If wrong, albums appear where a report was wanted: visible, not silent. |

## 2. Requirements

- **FR-F01** The walker shall take `.wma`, `.wv` and `.aac` as audio, never as
  unplayable.
  `tests/infrastructure/test_scanning_formats.py::test_the_widened_suffixes_are_taken`
- **FR-F02** When a source with one of the three suffixes is opened, the
  decoder chooser shall return the packet reader, which counts packet
  timestamps back into frame positions; cue slices, the equalizer, the
  visualiser and gapless depend on it.
  `tests/infrastructure/test_scanning_formats.py::test_each_widened_format_decodes_through_the_packet_reader`
- **FR-F03** If such a file cannot be decoded, then the transport shall raise
  the domain's playback error, which the window catches in one place to say so
  and release the device. Files in the wild will differ from the fixture, so
  this is the ordinary case.
  `tests/infrastructure/test_scanning_formats.py::test_a_widened_suffix_that_will_not_decode_says_so`,
  `tests/ui/test_saying_a_track_will_not_open.py`
- **FR-F04** When such a file is probed, the probe shall read album artist,
  title, date, genre, disc and track number where stated, under the names the
  resolution rules read. ASF (WMA) is the fourth tag shape; APEv2 (WavPack),
  iterated as keys, the fifth. Raw AAC states no tags.
  `tests/infrastructure/test_scanning_formats.py::test_asf_tags_arrive_under_the_domain_names`
- **FR-F05** If such a file states no readable tags, then the probe shall report
  the values absent without raising, so the folder assembles as usual.
  `tests/infrastructure/test_scanning_formats.py::test_an_untagged_widened_file_still_assembles`
- **FR-F06** The probe shall report a stated depth of nought for WMA and AAC, so
  `is_bit_perfect` is false for either in every mode; `LOSSY_FAMILIES` in
  `stellody/domain/formats.py` names both by codec, so a header depth changes
  nothing. Without it a container's depth would badge a lossy track as
  untouched.
  `tests/infrastructure/test_scanning_formats.py::test_a_lossy_widened_format_states_no_depth`,
  `tests/domain/test_output_request.py::test_a_widened_lossy_source_is_never_bit_perfect`,
  `tests/infrastructure/test_exclusive_refusal.py::test_a_lossy_source_is_refused_exclusive_for_the_file`
- **FR-F07** The probe shall report the bits per sample a WavPack file states.
  `tests/infrastructure/test_scanning_formats.py::test_wavpack_keeps_the_depth_it_states`
- **FR-F08** The walker shall name `.ape`, `.mpc`, `.dsf`, `.dff`, `.tta`,
  `.tak`, `.m4b` and `.caf` as unplayable, so a folder holding only those
  raises one finding naming how many files and which formats.
  `tests/infrastructure/test_scanning_formats.py::test_the_formats_left_out_are_still_reported`
- **NFR-F-TEST-001** Every fixture is encoded into a temporary directory at test
  time; the tree holds no `.wma`, `.wv` or `.aac` file, staged or not.
  `tests/structural/test_no_committed_audio.py::test_no_fixture_audio_is_committed`
  (invariant 21); fixtures are built by `tests/infrastructure/widened_support.py`.
- **NFR-F-TEST-002** Every fixture states its sample format: the WavPack encoder
  defaults to `u8p`, so an unstated fixture reports depth 8 and passes while
  proving the wrong thing. Held by FR-F07's cases at `s16p` and `s32p`.
- **NFR-F-HONEST-001** The README states that these three formats are proved by
  generated fixtures and names those reported rather than played (Oliver's
  ruling). Verified by inspection.
- **NFR-F-MAINT-001** Every module holding these rules stays within the line cap
  and out of the danger band; domain and application hold 100% branch
  coverage. `.\gate.ps1`, read by exit code.

## 3. Data

`AUDIO_SUFFIXES` in `infrastructure/walker.py` includes FR-F01's suffixes;
`UNPLAYABLE_SUFFIXES` is FR-F08's list. `PACKET_SUFFIXES` in
`infrastructure/decode.py` holds the three beside `.m4a` and the picture
suffixes, which is how FR-F02's chooser routes them.
