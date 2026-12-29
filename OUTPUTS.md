# Choosing the output device

Which sound device Stellody plays through. EARS requirements, each naming its
test; all are Must.

## 1. Scope and background

Stellody follows the system's default output unless the listener picks a
device; the list holds only playable devices and stays current. Choosing
changes where a stream opens, never its samples.

**In:** a bottom-strip button opening a vertical list; the same list in the
Sound menu; a System default entry; live updates; the choice remembered; a
chosen device missing, leaving or returning. In Radio mode a station plays on
the device in use, always shared; the exclusive switch is hidden (`RADIO.md`
FR-R41) and a station follows a move by connecting again (FR-R73).

**Out:** input devices; changing the system default; several devices at once;
a device per track, album or genre; device format, volume or enhancements;
ASIO; renaming devices.

**What the design rests on:**

- `WasapiPlayback` (`infrastructure/audio.py`) opens every stream on its
  device; `use_device` sets it for later streams.
  `Transport._reopen_in_place` reopens the track in hand at its position,
  paused if it was.
- Windows names devices fully only under WASAPI; two outputs can share a name,
  told apart only by endpoint identity. The bundled PortAudio lacks
  `PaWasapi_GetDeviceId`, so matching is by name and position
  (NFR-O-PORT-001).
- Windows reports default moves and list changes itself (FR-O23); elsewhere
  Qt's `audioOutputsChanged` does.
  PortAudio's list is fixed until retaken, which closes every open stream, so
  it is retaken only on the way into opening one.
- Stored by endpoint identity, shown by name; nothing reaches the network
  (invariant 12).

| Term | Meaning |
|---|---|
| Output device | One the system lists as able to play: Windows' active render endpoints (`IMMDeviceEnumerator::EnumAudioEndpoints`), elsewhere `QMediaDevices.audioOutputs()`. |
| The choice | The listener's last pick: System default or one device. |
| The device in use | Where the open stream plays; differs from the choice only while the chosen device is missing or refused. |
| Endpoint identity | The system's id for a device; survives renames and separates namesakes. |

## 2. Requirements

### 2.1 Functional

- **FR-O01** The bottom strip shall place the choose-device button
  (`assets/choose-audio-device.png`) immediately after the sound group's rule,
  before the exclusive switch (Oliver's ruling).
  `tests/ui/test_output_button.py::test_the_button_sits_after_the_rule_before_exclusive`
- **FR-O02** When the button is pressed, the strip shall open the output list
  as a vertical list anchored to it.
  `tests/ui/test_output_button.py::test_a_press_opens_the_list`
- **FR-O03** The list shall name System default first (Oliver's ruling).
  `tests/domain/test_output_choice.py::test_system_default_leads_the_list`
- **FR-O04** The list shall name only devices able to play (Oliver's ruling).
  `tests/infrastructure/test_output_list.py::TestTheRealList::test_the_list_is_read_from_the_outputs_alone`,
  plus a demonstration on the reference machine.
- **FR-O05** The list shall use the system's names, numbering repeats ` (2)`,
  ` (3)` in the system's order (Oliver's ruling).
  `tests/domain/test_output_choice.py::test_a_repeated_name_is_numbered_in_listed_order`
- **FR-O06** The list shall tick the chosen device while it is present and
  opened, else System default (Oliver's ruling).
  `tests/ui/test_output_button.py::test_the_choice_is_marked`,
  `tests/domain/test_output_choice.py::test_a_refused_choice_leaves_the_tick_on_the_system_default`,
  `tests/application/test_choosing_an_output.py::TestARefusal::test_the_tick_is_on_the_default_it_plays_on`
- **FR-O07** When an entry is chosen, the transport shall reopen the track in
  hand there at its position, paused if it was; with nothing loaded the next
  stream opens there (Oliver's ruling).
  `tests/application/test_choosing_an_output.py::TestChoosing::test_choosing_reopens_in_place`,
  `tests/application/test_choosing_an_output.py::TestChoosing::test_a_paused_track_stays_paused`
- **FR-O08** If the chosen device refuses the stream, then the transport shall
  play on the system default and the status line shall name the device and
  reason. The choice stays; the device is retried only when chosen again or
  after leaving the list and returning. At a track boundary the next track
  opens on the default paused, said as `REFUSED_HELD_MESSAGE` (OQ-O5).
  `tests/application/test_choosing_an_output.py::TestARefusal::test_a_refusal_falls_back_to_the_default`,
  `tests/ui/test_output_messages.py::test_a_refusal_is_said`,
  `tests/application/test_a_lost_device_between_tracks.py::test_a_stale_device_failing_at_a_seam_holds_the_music`,
  `tests/ui/test_output_messages.py::test_a_refusal_at_the_next_track_is_said_by_the_poll`
- **FR-O09** The window shall store the choice by endpoint identity and restore
  it at launch (Oliver's ruling).
  `tests/ui/test_output_settings.py::test_the_choice_outlasts_a_launch`
- **FR-O10** If the remembered device is absent at launch, then the transport
  shall play on the system default; the window keeps the choice and says once
  that the device is missing (Oliver's ruling).
  `tests/application/test_choosing_an_output.py::TestAMissingChoice::test_a_missing_choice_plays_on_the_default`,
  `tests/ui/test_output_messages.py::test_a_missing_device_is_said_once`
- **FR-O11** If the device in use leaves the list while a track is loaded, then
  the transport shall pause it and the next play opens it on the system default
  from there; the status line says the device disconnected. Music never goes to
  the speakers without a press (Oliver's ruling, OQ-O5).
  `tests/application/test_choosing_an_output.py::TestWhatALossDoesToTheTrackInHand`,
  `tests/ui/test_output_messages.py::test_a_disconnect_while_playing_is_said`,
  `tests/ui/test_output_messages.py::test_a_disconnect_with_nothing_playing_is_said`
- **FR-O12** While the chosen device is missing, when it reappears, the
  transport shall reopen the track in hand on it at its position, paused if it
  was. `tests/application/test_choosing_an_output.py::TestWhatALossDoesToTheTrackInHand`
- **FR-O13** When the system reports an output change, the window shall retake
  the list, even while it is open (Oliver's ruling).
  `tests/ui/test_output_list_follows.py::test_a_new_device_appears`,
  `tests/ui/test_output_list_follows.py::test_a_removed_device_leaves`, plus
  the timing of A-O02.
- **FR-O14** While the chosen device is missing, the list shall still name it,
  marked not connected; System default carries the tick.
  `tests/domain/test_output_choice.py::test_a_missing_choice_is_still_listed`,
  `tests/domain/test_output_choice.py::test_a_missing_choice_leaves_the_tick_on_the_system_default`,
  `tests/ui/test_output_list_follows.py::test_the_tick_moves_to_where_the_music_goes`,
  `tests/ui/test_output_list_follows.py::test_the_tick_goes_back_with_the_device`
- **FR-O15** While System default is the choice, when the system default moves,
  the next stream shall open on the new default. If the old default is still
  listed, the track in hand moves as it was, playing or paused, after the
  hold of FR-O24 where that applies; if gone, it pauses (FR-O11). A move leaves music on a named device alone; music on the
  default only because the choice is missing or refused is paused (Oliver's
  ruling). `tests/infrastructure/test_output_devices.py`,
  `tests/application/test_choosing_an_output.py::TestTheSystemMovingItsDefault::test_the_default_is_followed`,
  `tests/application/test_a_device_arriving.py`,
  `tests/ui/test_output_composition.py::test_whether_the_default_left_reaches_the_transport`
- **FR-O16** The window shall judge whether exclusive output is offered against
  the device in use. `tests/ui/test_exclusive_follows_the_device.py`
- **FR-O17** The Sound menu shall hold an Output device submenu beside
  Exclusive output with the same entries, order and tick (Oliver's ruling).
  `tests/ui/test_output_menu.py::test_the_menu_mirrors_the_list`
- **FR-O18** The focus ring shall stop on the button in its drawn place; in the
  open list arrows move, Enter chooses and Escape closes it unchanged.
  `tests/ui/test_output_button.py::test_the_ring_stops_on_it_straight_after_mute`,
  `tests/ui/test_output_button.py::test_the_list_is_keyboard_driven`,
  `tests/ui/test_output_button.py::test_escape_leaves_the_choice_alone`
- **FR-O19** The button shall carry the tooltip "Choose the output device".
  `tests/ui/test_output_button.py::test_the_tooltip_names_the_press`
- **FR-O20** While the list is open, when the button is pressed, the list shall
  end closed; the button tells Windows' replay of the closing press from a
  first click. `tests/ui/test_output_button.py::test_a_second_press_closes_it`,
  `tests/ui/test_output_button.py::test_a_press_anywhere_else_closes_it_without_swallowing_the_next`,
  `tests/ui/test_output_button.py::test_choosing_a_line_leaves_the_list_able_to_open_again`
- **FR-O21** When music starts, resumes or moves device on Windows, if Windows'
  Volume mixer holds Stellody at nought or muted, then the status line shall say
  so and where to change it (Settings > System > Sound > Volume mixer).
  Stellody never changes that setting (Oliver's ruling). Windows keeps it per
  program and device, so it outlasts a reinstall; a run from source is
  `python.exe` with its own. Elsewhere nothing is asked.
  `tests/domain/test_system_volume.py`,
  `tests/application/test_system_silence.py`,
  `tests/ui/test_output_messages.py::test_windows_holding_stellody_silent_is_said`,
  plus a real setting read off the reference machine.
- **FR-O22** Every open, start, stop and close of the output stream shall wait
  for any other in progress, whichever thread asks. While one is in progress,
  which rates the device takes exclusively shall be answered unknown rather than
  wait or retake PortAudio's list. That question shall be asked when the output
  moves, the device list changes, an output is chosen, Radio mode is left or a
  different song loads; never on the transport's tick. The output moving and
  the list changing are each written in the diary. Rationale: retaking the list
  beside a stream being closed crashed in `Pa_CloseStream` after a USB device
  was unplugged and replugged with a station playing.
  `tests/infrastructure/test_device_relisting.py`,
  `tests/ui/test_exclusive_follows_the_device.py::test_the_device_is_asked_on_events_never_on_the_tick`,
  plus the unplug repeated on a packaged build.
- **FR-O23** When Windows moves its default output or changes its list, the
  output watcher shall hear it from Windows itself
  (`IMMNotificationClient`) and read both from Windows, never from what Qt
  keeps. Rationale: a default move went unreported by Qt (2026-12-28).
  `tests/infrastructure/test_endpoint_watch.py`, plus headphones switched off
  on a packaged build.
- **FR-O24** When the default moves between two devices both already listed,
  the transport shall stop the music at once; once the device left has gone it
  stays paused (FR-O11), else after `SETTLE_MS` it carries on at the new
  default. Rationale: Windows moves the default 0.28 s before headphones
  leave the list. A station is held the same way (`RADIO.md` FR-R84).
  `tests/application/test_an_output_settling.py`,
  `tests/infrastructure/test_output_devices.py::TestAMoveWhoseReasonIsNotYetClear`

### 2.2 Non-functional

- **NFR-O-PERF-001** A connect or disconnect shall show in the list within 2
  seconds of the system's Sound settings. Met over five Bluetooth cycles on the
  reference machine: the list changed first every time (OQ-O4).
- **NFR-O-PERF-002** While a track plays, a list change shall not retake
  PortAudio's list unless FR-O11 or FR-O12 acts on it.
  `tests/infrastructure/test_output_list.py::test_a_list_change_leaves_the_stream_alone`
- **NFR-O-PERF-003** Ending a stream shall not wait on a write to a device that
  has gone: the stream is cut off before its feeder is waited for.
  `tests/infrastructure/test_a_write_that_never_returns.py`
- **NFR-O-PRIV-001** Device names and identities live only in settings; no diary
  line Stellody composes names them. Qt warnings are copied in verbatim
  (`infrastructure/qt_messages.py`), so one naming a device would carry it;
  untested.
- **NFR-O-MAINT-001** The house limits hold: full branch coverage of domain and
  application, every module within `LINE_CAP` and out of the danger band. The
  button lives in `SoundControls` (`ui/sound_controls.py`).
- **NFR-O-PORT-001** The button and list exist on Windows, macOS and Linux
  (Oliver's ruling), each verified by hearing every listed device on a real
  machine. On Windows the list comes from the endpoint enumeration and the n-th
  device of a name is the n-th WASAPI output of that name (`opener_position`),
  trusted only while both lists agree name for name. On macOS Qt's names match
  CoreAudio's. On Linux nothing matches across Qt and ALSA, so the stream opens
  on PortAudio's `pulse` device with `PULSE_SINK` set to Qt's id for that open
  (`infrastructure/pulsesink.py`); without a sound server, by name; an unknown
  sink opens on the system default. An unmatched device is a refusal (FR-O08).

### 2.3 Data

In `ui/settings_keys.py`: `output_device` holds the chosen endpoint identity
(empty is System default); `output_device_name` holds its name when chosen, so
FR-O10 can name it while missing.

## 3. Settled questions

| # | Question | Answer |
|---|---|---|
| A-O01 | Does Qt's list match the system's sound settings? | Yes; every device was heard on all three machines. |
| A-O02 | Does `audioOutputsChanged` fire on Bluetooth connect and disconnect? | Yes, in bursts (OQ-O4), though not for every default move (FR-O23). |
| OQ-O1 | Which PortAudio device is which of two namesakes? | Enumeration order (NFR-O-PORT-001). |
| OQ-O2 | Can Qt's and PortAudio's lists match in the Flatpak? | By sink, not name. |
| OQ-O3 | Do Qt's names match CoreAudio's on macOS? | Yes. |
| OQ-O4 | Does Qt report Bluetooth changes on Windows? | The list, yes: over five cycles each change reached it before Sound settings changed. A default move can go unreported, so Windows is heard directly (FR-O23). |
| OQ-O5 | What governs the chosen device leaving and returning? | No music to the speakers without a press (FR-O11, FR-O12). |
