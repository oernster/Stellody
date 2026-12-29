# Decisions and trade-offs

The deliberate choices Stellody rests on: what was chosen, what it costs and
why. Detail lives in [ARCHITECTURE.md](ARCHITECTURE.md) and the specifications;
[PLAN.md](PLAN.md) holds what is deliberately not planned.

## The product

**Local first, one listener, one machine.** Everything is kept on the computer
it runs on: no server, account or sync. The library plays offline; only Radio
mode needs the internet. The notes reach another machine only in a backup.

**Python and PySide6** rather than Rust or Go, so the test gate, structural
guards and delivery recipe proved elsewhere carry over. The cost is a larger
runtime and packaging that takes more care.

**Specification before code.** Each feature area is written as requirements
naming their tests, with what it will not do. A ruled-out idea stays ruled out;
keeping the specifications true is work.

**What it is not.** It plays music the listener owns, with public radio beside
it; no subscription catalogue, ripping, device sync or tag writing. A small
surface can be held to a high bar.

## Privacy and the network

**A named few modules may reach the network**: cover search, the update check,
the discovery catalogues, the radio directory, a station and the second-launch
pipe. A structural test holds the list; shops, donations and a station's
homepage are handed to the browser. Every new way out must be argued for.

**Nothing names the listener; no credential compiled in.** No account,
telemetry, identifier or scrobbling. Only sources needing no key are used,
since a key in open source is a published key; so discovery is limited to
MusicBrainz and ListenBrainz.

**Update checks are daily and quiet** unless there is news; one asked for always
answers. The cost is one unprompted request a day.

**No encryption at rest; a plain-text diary** in Stellody's own data directory,
where a sandbox cannot discard it (Oliver's ruling). The diary has found faults
reading the source could not; anyone with the account can read it.

## The library

**Read, never written.** Music files are opened for reading only; nothing is
written under the library root and the Linux build may only read. Corrections
live in Stellody's store. The cost: music in unrelated places must be gathered
under one root.

**Folders group albums; tags name them.** Tags may join folders but never split
one, so albums are what the person who ripped them meant. Two recordings whose
tags resolve alike show as one.

**Raw tags stored, corrections layered on loading.** An improved rule reaches
the library without a rescan; the working out repeats at every load.

**A rescan reads only what changed and deletes nothing.** A folder unchanged in
size and time is reused; an unreachable folder changes nothing. Unplugging a
drive costs nothing; an edit keeping size and time exactly goes unnoticed.

**A lossy copy beside its lossless original is not a second album**, judged by
disc, track and length. Two different recordings of equal length could in
principle be paired.

**A track can be part of a file**, so a cue sheet is a first-class album.
Queueing, shuffle and gapless are written once; every decoder must start and
stop at a frame.

**Unknown stays unknown; supported means proved.** A depth, date or genre the
file does not state is held as unknown. A format plays only when a generated
file in it plays end to end; a few real lossless formats are therefore not
played.

**Ratings and plays follow the album identity**, so they survive a rename or
rescan; a play counts only when a track reaches its end.

**The listener's notes share the library's database** (Oliver's ruling).
Ratings, plays, corrections, album edits and radio favourites sit beside the
scan index in one file. That keeps one file to open and back up, lets a change
spanning both land at once and moves no data already on anyone's machine. A
rescan touches only the index. The cost: a file too damaged to open is set
aside whole; nothing is lost, yet the notes are missing until a backup is
restored.

**Search is a plain pass over what is shown**, not SQLite's full-text index,
which would hold raw tags. A filter that hides a match says so, so a filter left
on never passes for an album gone missing. The work grows with the library.

**Compilations are one artist; genres are a settled list.** Every compilation
spelling shows as Various Artists, ordered by title with numbers as numbers.
Genres match the catalogues' spelling with tags mapped onto them; the mapping
needs keeping up.

**Cover art from the folder; online only when asked.** No file carries a
catalogue identifier, so an automatic match could attach the wrong cover.
A failure of the moment is asked again; "not found" is taken as the answer and
a search never answered says so. Quitting mid-lookup may wait a few seconds.

## Backups

**A backup carries the listener's notes, not what can be rebuilt**: the
database, discovery answer, catalogue memory, genre cache and shop list. It is
small and quick; covers and waveforms are rebuilt after a restore.

**Judged by each file's shape; old backups always restore.** A change of shape
adds an upgrade step and never removes one, so the code reading old shapes only
grows.

**A restore completes at the next start**, never under a running copy, with a
safety backup first and the old files put back on failure. The cost is a
restart.

## Playback and sound

**Its own audio pipeline** through libsndfile, FFmpeg and PortAudio rather than
Qt's player, which cannot play part of a file or equalise. It gains cue tracks,
an equalizer and gapless joins; it owns its threading and the bundled FFmpeg
makes the package GPL-3.0.

**Shared by default; bit perfect only when proved.** Exclusive output is offered
only where the device can take the song; the readout says bit perfect only with
exclusive granted at the file's format, full volume and a flat curve. No
levelling.

**The device is asked on events; its stream changes one at a time.** What the
device takes is asked when something changes rather than on a timer; every
change to the stream waits for any other. A timer kept the driver busy four
times a second and let a device listing run beside a stream closing on another
thread, which crashed on unplugging a USB device. The cost is a moment when the
answer is unknown; unknown stands nothing down.

**The transport works by state, not timing.** Back returns to the start, then a
track back; Next always moves on; a pause is never an ending. Every press does
the same thing whatever its timing.

**Video follows the sound**: a bonus video plays as a track with the sound as
the clock. Nothing beyond playing it.

**A hand-written equalizer and a watching visualiser.** A flat curve leaves
samples untouched; a lift is heard as a lift, with a limiter catching the
moments it would take past full scale rather than the whole track turned down
in advance. The visualiser can never alter a sample. The filters are
Stellody's to maintain.

**Music never moves to the speakers without a press.** A device that
disappears pauses the track; a station whose device goes stops, ready to play
again. Nothing plays aloud by surprise.

**Output changes are heard from Windows itself**, not through the interface
toolkit, which can miss one. A change is known the moment Windows makes it. The
cost is Windows-only code for Stellody to maintain; elsewhere the toolkit is
still the source.

**An unexplained move is held until it explains itself.** Windows moves the
sound before saying that headphones have gone, so the first word of a move
does not say whether the listener chose it. The music stops for up to half a
second while that becomes clear. The cost is a short silence when a listener
switches on purpose; the gain is that the speakers never sound unasked.

**Windows' own volume is reported, never reset** (Oliver's ruling): resetting it
would override a choice the listener or Windows made. The cost is a trip to the
system's settings.

**The waveform shows loudness**, measured once per file and abandoned when the
listener moves away. A whole-album file still takes seconds.

## Radio mode

**A second mode, not a second program.** The library waits untouched behind it;
switching stops the other's sound. One window to learn; the two cannot play at
once.

**One open directory, asked politely.** Radio Browser needs no key or account.
One mirror at a time, repeated searches answered from memory, nothing on a
timer. A station played is counted with the directory (Oliver's ruling): its
identity goes, nothing about the listener. The data is only as good as its
volunteers keep it.

**The library's own chain, shared and live.** A broadcast is lossy, so
exclusive output has nothing to keep untouched. There is no pause; Play joins
live. A dropped stream reconnects for a while, then says so.

**Countries by flag; filters that do not stick** (Oliver's ruling). A filter
lasts until cleared and is never saved, so a later visit is never silently
narrowed.

**Favourites kept with the library**, in its database, so a backup carries
them; logos are fetched again rather than backed up.

**Never left running out of sight.** Entering Radio mode stops a running
discovery search once the listener agrees (Oliver's ruling); a quit while a
station connects leaves at once.

**A station shows itself and the time heard**, not a waveform or a seekable
position: a broadcast has no length. Browsing while a station plays needs the
globe or Stop.

**A logo from the station's own homepage** where the directory gives none
(Oliver's ruling), rather than a logo service that would be told every station
looked at. The cost is one request to the station's site, made once.

## Discovery

**Ask what is missing from the listener's own collection**, naming only artists
in the ticked genres. No inventory is sent and every suggestion traces to an
owned album; it is less personal than a recommender.

**Two sources, one question each.** MusicBrainz answers what an artist released,
ListenBrainz who sounds like them, each credited in its licence words.
Similarity comes from an experimental endpoint with no fallback.

**Polite, slow and remembered.** One gate paced below the published limit; a
refused artist is put back, never read as absent; every answer is kept for a
period, so runs differ over weeks (Oliver's ruling). A large run takes minutes.

**Nothing heavy while music plays.** The catalogue memory is read once and
written whole at quit; the Discover dialog is built unseen at launch. The cost
is memory held all session.

**A partial answer is still an answer**, saying what could not be asked. A run
of silences ends as unavailable, keeping the previous answer.

**Shared names abstain; what is owned is never offered back.** An exact name
match or nothing; a shared name is settled by held titles or reported. A few
names go unanswered.

**Only full albums are offered unless asked otherwise.** An album shorter than
the minimum the listener sets is left out, judged by the length most of its
editions share and raised to a longer deluxe edition; EPs and albums whose
length the catalogue does not state are left out unless their boxes are ticked.
A genuine short album is hidden until the minimum is lowered, as is one whose
editions the catalogue never counted (Oliver's ruling).

**Years narrow what is offered**, never who is asked; an undated album is hidden
while years are set.

**A genre needs real support**: enough votes beside the artist's leading one. A
stray tag cannot misfile a band; some secondary genres are lost.

**What a run takes in is chosen and its time stated** before it starts and
measured as it runs, so a long run is chosen knowingly.

**One answer, kept with its question.** A run works in the background and Stop
discards it; the answer on screen always matches what was asked.

**A taste profile is the whole selection** (genres, Include choices and years)
in one list shared by every genre chooser. A changed selection can update the
profile it came from rather than only start a new one, so refining a taste
keeps its name; the cost is one more choice in the save offer.

**The answer is read a page at a time**, capped at what a 13 inch display shows
(Oliver's ruling).

## Shops

**Shops are editable search addresses opened in the browser.** A broken shop is
an edit, not a release; a release's list merges with the listener's edits. No
prices, baskets, accounts, scraping or affiliate links; no relationship with any
shop.

## The interface

**Smaller by default**, so it fits a small high-resolution laptop; Qt's scale
overrides it. Thin rules have to draw themselves.

**One home for every colour; colour never alone.** Light and dark sets apart
from the stylesheet; every coloured distinction is also said in words or
artwork, with contrast checked by test.

**Two views of one library**, the grid and the list, keeping the selection
across a switch.

**Browsing is never dragged back**: the highlight follows playback only when the
track changes.

**Closing asks once; one copy runs.** Quit or keep playing from the tray, with
the answer rememberable; a second launch hands over to the running copy.

**Controls say what they do and stay put.** A control that cannot act is shown
off, never removed (Oliver's ruling); Radio mode hides what it has no use for
(Oliver's ruling). No control may say a feature is coming.

**Everything reachable from the keyboard and the menus**, with one focus ring
drawn on controls, never panes. Every new control needs its menu entry and ring
place.

**The playing name leads to its album** rather than a new button (Oliver's
ruling); in Radio mode it brings back the station.

**The way out stands alone on the left** of every dialog's button row (Oliver's
ruling); a pointer travels further.

**Reading dialogs read themselves; the guide uses the real controls' pictures**,
so it cannot drift.

**A window that does not fit is maximised** on its title bar's screen, never
partly off screen. The Discover dialog instead stands centred on its screen,
as tall as it needs up to that screen's height, its genres scrolling only
beyond that, so its buttons stay in reach on any screen (Oliver's ruling). It
moves as it grows.

## Building and installing

**Nuitka on Windows and macOS, each platform built on itself**, for smaller
packages; the Flatpak runs on its runtime's Python. It needs a machine of each
kind and an Apple account.

**Ship what a screen can show.** Pictures ship at the most pixels any screen
draws them; flags at album-art size as lossless WebP (Oliver's ruling); unused
Qt parts left out. The download is under half the size of shipping everything;
a new picture format or larger icon must be reflected in the build.

**Installed for one user by its own setup program**, without administrator
rights. It is compiled without the application it carries, so the download
holds one copy, not two.

**Two licences plus a commercial one.** The model is GPL-3.0, the interface
LGPL-3.0; the package is GPL-3.0 because of the model, the tag reader and two of
FFmpeg's codecs. A commercial licence therefore covers only the author's code.

**A website for the listener**: no source links, build steps or dates.

**Exact versions for what ships**, so a build of one commit is the same whenever
made; development tools have floors.

## Engineering

**Layers meeting in one composition root**, held by structural tests. The rules
are tested with no disk, network, clock or screen, at the cost of explicit
wiring.

**Complete coverage where it means something**: domain and application at 100%
branch; device, disk and screen layers tested but held to no figure, which only
mocks could meet.

**Small modules; every value has one home.** A line ceiling and one place each
for name, version, colours and icons. The cost is many small files.

**Threads are owned.** Each is held with the work on it until it ends and a
cancelled one stops where it stands; one stuck in a socket ends with the
process rather than being torn down beneath it.

**Tests with real parts**: no mocking library, Qt never mocked, every guard
proved by planting a violation. The suite runs on every core.
