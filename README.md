# <img width="128" height="128" alt="application-icon" src="https://github.com/user-attachments/assets/856669d1-6207-4f38-8ed6-816c6b05a40f" /> Stellody

**A free music player for the collection already on your computer, with
internet radio from around the world beside it.**

No account, subscription or adverts; nothing about you sent anywhere. Point it
at your music folder and it does the rest. It never changes one of your files.

[Download](https://stellody.co.uk/download.html) for Windows, macOS or Linux
&middot; [stellody.co.uk](https://stellody.co.uk/)

> **Commercial licences available.** Stellody is free and open source under
> GPL-3.0, with its interface layer under LGPL-3.0. If those terms do not suit
> what you are building, such as a closed-source product, a commercial licence
> can be bought from me separately. It covers my own code only;
> PySide6 keeps its own LGPL-3.0 licence. Stellody also uses mutagen
> (GPL-2.0-or-later) and an FFmpeg build linking libx264 and libx265
> (GPL-2.0-or-later). I cannot license those to you: a closed-source product
> would have to replace them or license them from their own authors. See
> [commercial licensing](https://ernster.dev/commercial-licensing.html).

## Why it exists

A well known music player once rewrote the information inside a collection's
files and damaged 33 albums. Stellody opens your files to read them, never to
change them; muddled labelling is reported and the file left as it was. The
test suite fails if that ever stops being true.
[Why it exists](https://stellody.co.uk/why.html) tells the story.

## Who it is for

Somebody with music files of their own who wants them played well and left
exactly as they are. Not a streaming service or a tag editor: no subscription
catalogue, CD ripping or phone sync. Its one stream is public internet radio;
it can point your browser at a shop selling what you are missing but sells
nothing itself.

## What you get

- **Library** ([page](https://stellody.co.uk/library.html)): covers or a list;
  search as you type; albums split across files, folders or bonus discs
  gathered into one; a genre and year filter that says when it hides a search's
  match; your own statement of what an album is, kept by Stellody and never
  written to the file; corrections you can undo; album art from your files or
  a search; stars, play counts and album ratings; bonus videos.
- **Backup** ([BACKUP.md](BACKUP.md)): everything Stellody knows in one zip,
  restorable here or elsewhere.
- **Playback** ([page](https://stellody.co.uk/playback.html)): gapless albums;
  an equalizer whose lifts are caught by a limiter, not clipped; bit perfect exclusive output on
  Windows and macOS; a remembered output device ([OUTPUTS.md](OUTPUTS.md)); a
  warning when Windows' Volume mixer holds Stellody silent; a visualiser in ten
  styles; each song's waveform to click along.
- **Radio mode** ([page](https://stellody.co.uk/radio.html),
  [RADIO.md](RADIO.md)): stations from the Radio Browser directory chosen by
  country flag; favourites in a sidebar with recent plays beneath; your own
  stations by address; M3U export and import; a filter by language, genre,
  codec and bitrate. Stations play through the library's equalizer, volume,
  visualiser and output device; the station playing fills the window with its
  logo and details.
- **Discovery** ([page](https://stellody.co.uk/discovery.html),
  [DISCOVERY.md](DISCOVERY.md)): tick genres and Stellody asks two public music
  catalogues what those artists made that you do not hold, plus who sounds like
  them; only full albums by default, with EPs and short albums when you ask;
  saved taste profiles you can update; answers kept so a second run asks only
  for the rest.
- **Shops** ([SHOPS.md](SHOPS.md)): a ticked album opened as a search on a shop
  you choose, from a list you can edit.
- **Formats** ([FORMATS.md](FORMATS.md)): FLAC, MP3, Ogg, Opus, WAV, AIFF, M4A
  (AAC or ALAC), WMA, WavPack and AAC, plus bonus videos as `.m4v`. WMA,
  WavPack and AAC are proved by fixtures generated in the test suite rather than
  by files in the wild. Monkey's Audio, Musepack, DSD, TAK, TrueAudio, CAF and
  M4B audiobooks are named in the health report rather than played.
- **Help**: a guide naming every button beside the picture the window draws.

The window is drawn below its built size so it fits a 13 inch 4K screen at
300% scaling; set `QT_SCALE_FACTOR` to choose your own.

## Your privacy

Your music plays with the internet switched off. These reach outside your
computer, each only as described:

- **Album art**, when you ask: MusicBrainz is sent the album's artist and title;
  the Cover Art Archive (and the Internet Archive storing its pictures) the
  release identifier it returned.
- **The update check**, shortly after start then daily: a fixed request naming
  the program alone.
- **Discovery**, when you ask: artist names from the ticked genres, plus a few
  titles in the cases [DISCOVERY.md](DISCOVERY.md) sets out; never your library
  as a whole.
- **Radio mode**, only while you use it: the directory is sent the country,
  filter and page asked for; playing a station tells it that station's identity,
  adding one to its public play count. The station is sent the request for its
  stream; its logo is fetched from the address the directory gives (failing
  that, one picture its homepage names). Nothing names you, your library or your
  machine; what a station's server records of a visit is its own affair.
- **Shops**, **a station's homepage link** and **the donation button** hand your
  browser an address; what is sent from there is the browser's doing.

Stellody keeps `stellody-diary.log` (starts, quits, discovery requests,
playback dropouts, logos that could not be fetched, Qt's warnings) and
`stellody-startup.log` (why it could not start) beside its database:
`%LOCALAPPDATA%\Stellody` on Windows, `~/Library/Application Support/Stellody`
on macOS, `~/.local/share/stellody` on Linux or
`~/.var/app/uk.codecrafter.Stellody/data/stellody` under Flatpak. Neither is
ever sent anywhere. Nothing is encrypted at rest: the store holds notes about
your library, not secrets.

## Stack

| Concern | Choice |
|---|---|
| Language | Python 3.13 |
| Interface | PySide6 |
| Tags | mutagen |
| Decode | soundfile, plus PyAV for M4A, WMA, WavPack, AAC and bonus videos |
| Output | sounddevice over PortAudio |
| Store | SQLite |
| Packaging | Nuitka on Windows and macOS, Flatpak on Linux |

## Installing

- **Windows:** run the setup program. It installs for you alone, with no
  administrator password; run again, it updates, repairs or removes.
- **macOS:** open the disk image and drag Stellody to Applications. It is signed
  and notarized.
- **Linux:** `flatpak install --user stellody.flatpak`, then
  `flatpak run uk.codecrafter.Stellody`. It can read your home directory and
  removable drives but write to none of them.

## Running from source and testing

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python main.py
.\gate.ps1
```

`gate.ps1` runs black, flake8, ruff and the suite, stopping at the first
failure; the suite gates at 100% branch coverage over the domain and
application layers ([TESTING.md](TESTING.md)).

## Building

Each platform builds on itself: `python buildexe.py` then
`python buildinstaller.py` on Windows, `python builddmg.py` on macOS,
`./build_flatpak.sh` on Linux ([DEVELOPMENT.md](DEVELOPMENT.md)).

## For developers

[ARCHITECTURE.md](ARCHITECTURE.md) (the invariants and their tests),
[TESTING.md](TESTING.md), [DEVELOPMENT.md](DEVELOPMENT.md),
[DECISIONS-TRADEOFFS.md](DECISIONS-TRADEOFFS.md), [PLAN.md](PLAN.md) and
[TECH_DEBT.md](TECH_DEBT.md).

## Supporting the project

Stellody is free and stays free. There is no paid tier, no licence key and no
feature held back behind a donation. If it has replaced something you were
paying for, a donation supports its maintenance and continued development.

<a href="https://www.paypal.com/ncp/payment/A7PWRKSKXHBGC"><img src="docs/donate.png" alt="Donate to Stellody" width="120"></a>

## Licence

Dual licensed; see `LICENSE` for the mapping. The model (domain, application,
infrastructure and shared layers with `main.py`, the build scripts and the
tests) is under GPL-3.0; the interface layer is under LGPL-3.0, to align with
Qt. The Windows setup program's own code under `installer/` is under LGPL-3.0.

A packaged build bundles mutagen (GPL-2.0-or-later) with FFmpeg through PyAV.
The FFmpeg libraries report LGPL-3.0-or-later; that build also links libx264 and
libx265 (GPL-2.0-or-later). The packaged application as a whole is distributed
as a GPL-3.0 work. Nothing here encodes video.

[`THIRD-PARTY-NOTICES.txt`](THIRD-PARTY-NOTICES.txt) names every bundled
library, says where its source is and reproduces its notices. Every build
carries it with the licence texts; the Help menu shows all of them.

A commercial licence for my own code is also available, separately from the
open-source licences: see
[commercial licensing](https://ernster.dev/commercial-licensing.html).
