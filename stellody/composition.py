"""The composition root: the one place that wires infrastructure to the UI.

This module sits above the layer boundaries on purpose. The composition root
is two modules (Oliver's ruling): this one builds the window; `launch.py` runs
it. Nothing else in the package is allowed to reach both sides.
"""

from __future__ import annotations

import sys
import time
from collections.abc import Callable

from stellody.application.artwork import AlbumArt
from stellody.application.choosing_covers import ChooseCover
from stellody.application.compilation_cost import CompilationCost
from stellody.application.discovering import Discovery
from stellody.application.editing import TagEditing
from stellody.application.expanding import Expansion
from stellody.application.listening import ListeningLog
from stellody.application.loading import LoadLibrary
from stellody.application.pictures import Pictures
from stellody.application.radio_directory import RadioDirectory
from stellody.application.radio_library import RadioLibrary
from stellody.application.radio_playing import RadioPlayer
from stellody.application.radio_service import RadioService
from stellody.application.repairs import Repairs
from stellody.application.scan import ScanLibrary
from stellody.application.shapes import TrackShapes
from stellody.application.shop_editing import ShopEditing
from stellody.application.shopping import Shopping
from stellody.application.transport import Transport
from stellody.application.updates import UpdateService, platform_key_for
from stellody.infrastructure import backup_file, diary, discovery_file, output
from stellody.infrastructure.artwork import FileArtwork
from stellody.infrastructure.atomic import written_text
from stellody.infrastructure.audio import WasapiPlayback
from stellody.infrastructure.browsing import SystemBrowser, SystemClipboard
from stellody.infrastructure.catalogue import MusicBrainz
from stellody.infrastructure.catalogue_series import MusicBrainzSeries
from stellody.infrastructure.courtesy import REQUEST_GAP_S, Gate
from stellody.infrastructure.cover_search import ArchiveCovers
from stellody.infrastructure.covers import EmbeddedPictures
from stellody.infrastructure.dropouts import DropoutWatch
from stellody.infrastructure.fetching import Fetcher
from stellody.infrastructure.held_memory import FileCatalogueMemory
from stellody.infrastructure.live_reader import LiveStations
from stellody.infrastructure.logo_cache import (
    HOMEPAGE_CAP_BYTES,
    LOGO_CAP_BYTES,
    LogoCache,
)
from stellody.infrastructure.output_devices import OutputDevices
from stellody.infrastructure.paths import art_cache_dir, radio_logo_dir, shape_cache_dir
from stellody.infrastructure.probe import AudioProbe
from stellody.infrastructure.radio_browser import (
    QtMirrorRecords,
    RadioBrowserTransport,
    shuffled,
)
from stellody.infrastructure.radio_rows import LogoRecordsOnDemand
from stellody.infrastructure.resting import resting
from stellody.infrastructure.shop_file import FileShopBook, FileShopList
from stellody.infrastructure.similarity import ListenBrainz
from stellody.infrastructure.station_stream import (
    connect,
    fetch_logo,
    homepage_icons,
)
from stellody.infrastructure.store import SqliteLibraryStore
from stellody.infrastructure.textfile import SidecarTextReader
from stellody.infrastructure.update_source import GitHubReleases
from stellody.infrastructure.video import VideoReader
from stellody.infrastructure.walker import FolderWalker
from stellody.infrastructure.waveform import FileWaveforms
from stellody.shared.version import __version__
from stellody.ui.main_window import MainWindow


def scan_session(database: str):
    """Open a scanner and its own store, on whichever thread asks for one.

    SQLite refuses a connection used from a thread other than the one that
    made it, so the scan cannot borrow the window's. It opens its own against
    the same file and hands it back to be closed when the scan ends.
    """

    def open_session() -> tuple[ScanLibrary, SqliteLibraryStore]:
        store = SqliteLibraryStore(database)
        scanner = ScanLibrary(FolderWalker(), AudioProbe(), SidecarTextReader(), store)
        return scanner, store

    return open_session


def radio_service(engine: WasapiPlayback, store: SqliteLibraryStore) -> RadioService:
    """Radio mode over the library's engine and database (RADIO.md 15, 16).

    The logos' records open a connection for each call, since errands off the
    interface thread fetch them; favourites and history borrow the store's.
    """
    database = store.database
    directory = RadioDirectory(
        RadioBrowserTransport(), QtMirrorRecords(), time.monotonic, shuffled
    )
    logos = LogoCache(
        lambda address: fetch_logo(address, LOGO_CAP_BYTES),
        lambda homepage: homepage_icons(homepage, HOMEPAGE_CAP_BYTES),
        LogoRecordsOnDemand(database),
        radio_logo_dir(),
        time.time,
    )
    player = RadioPlayer(engine, LiveStations(connect), directory.count_play)
    library = RadioLibrary(store.radio_store(), time.time, written_text)
    return RadioService(player, directory, logos, library)


def build_window(
    store: SqliteLibraryStore,
    leave: Callable[[], None] | None = None,
    note: Callable[[str], None] | None = None,
    recall: FileCatalogueMemory | None = None,
    devices: OutputDevices | None = None,
) -> MainWindow:
    """Assemble the window over a store, with real adapters behind every port.

    One artwork store rather than two. Reading a cover and keeping a chosen one
    are separate services over the same directory, so a picture chosen from the
    archive is found by the reader afterwards instead of sitting in a second
    cache nothing consults.

    This is the only module that may name the search client or the update
    source. Those two, the fetcher the catalogues ask through and the channel a
    second launch speaks over are the four modules able to open a connection;
    `tests/structural/test_offline.py` says so rather than a comment.
    """
    # One gate per host rather than per client: a gap owed to MusicBrainz is
    # owed by everything that asks it anything, so the run, an expansion and
    # the cover search share this one.
    gate = Gate()
    asking, similar, volumes = Fetcher(gate), Fetcher(), Fetcher(gate)
    catalogue = MusicBrainz(asking)
    # One memory of what the catalogues said, shared by the run, its price
    # and the expansion, so its lock is the one lock over the one file. Handed
    # in by `main`, which writes it as the application quits.
    if recall is None:
        recall = FileCatalogueMemory()
    artwork = FileArtwork(art_cache_dir(), EmbeddedPictures())
    listening = ListeningLog(store)
    listening.load()
    # Every stream is opened through this, so one that follows a move of the
    # system's output is opened where the output went. A test hands in its own.
    devices = devices if devices is not None else OutputDevices()
    # Every block the device ran dry before it arrived goes into the diary,
    # so static heard under load can be matched to a line. One engine for the
    # library and the radio alike, so a station is heard through the same
    # chain (RADIO.md FR-R24) and only one source plays at a time.
    engine = WasapiPlayback(
        opener=devices.open_output,
        dropouts=DropoutWatch(diary.note),
        rates=devices.exclusive_rates,
    )
    window = MainWindow(
        scan_session=scan_session(store.database),
        loader=LoadLibrary(store),
        # FR-O21: what the system's own mixer does to the music.
        transport=Transport(engine, system_volume=output.system_volume),
        radio=radio_service(engine, store),
        settings=store,
        # The platform question is asked HERE, where infrastructure may be
        # reached; the answer then travels as a value the window can show.
        exclusive_refusal=(
            "" if output.offers_exclusive() else output.NO_EXCLUSIVE_ON_LINUX
        ),
        shapes=TrackShapes(FileWaveforms(shape_cache_dir())),
        listening=listening,
        art=AlbumArt(artwork),
        chooser=ChooseCover(ArchiveCovers(gate), artwork),
        repairs=Repairs(store),
        tag_editing=TagEditing(store),
        pictures=Pictures(VideoReader),
        # Two services rather than one because neither catalogue answers both
        # questions; two gates rather than one because a gap owed to one
        # host says nothing about the other.
        discovery=Discovery(
            catalogue=catalogue,
            similarity=ListenBrainz(similar),
            pause=resting((asking, similar, volumes)),
            # What a candidate plays does not change between runs, while
            # asking costs a second each at the rate the catalogue permits.
            memory=discovery_file.FileGenreMemory(),
            # What either catalogue has already said, so a second run over the
            # same library gives the same answer rather than whatever the
            # service felt like that minute. Shared with the expansion below,
            # so an artist opened once is known to the next run as well.
            recall=recall,
            # The other volumes of a compilation, asked through the same gate
            # as the catalogue since it is the same host. FR-D69.
            series=MusicBrainzSeries(volumes),
        ),
        write_discovery=discovery_file.write,
        # What including compilations would add to a run, priced before it is
        # asked for. Read from the same memory the run reads, at the same gap
        # the catalogue's client is paced to, so the price and the run cannot
        # disagree about either. FR-D52.
        compilation_cost=CompilationCost(
            recall=recall,
            request_gap_s=REQUEST_GAP_S,
        ),
        # What the results dialog is made of: the file read back, plus the one
        # question a candidate artist is worth asking. The expansion is given
        # its own client over the SAME gate, so the two cannot come to ask
        # MusicBrainz twice inside the gap its terms require while a run is
        # still going on behind an open dialog.
        discovery_results=discovery_file.FileDiscoveryResults(),
        # What the results screen's genre filter judges a candidate by: the
        # same file the run keeps its answers in, read afresh each time the
        # screen opens. FR-D54.
        genre_memory=discovery_file.FileGenreMemory(),
        expansion=Expansion(
            catalogue=MusicBrainz(Fetcher(gate)),
            pause=time.sleep,
            recall=recall,
        ),
        # Taking a ticked album to a shop. Nothing here opens a connection:
        # the browser is handed an address and does the asking itself, which
        # is why this needs no entry in the offline test's list.
        shopping=Shopping(
            shops=FileShopList(),
            opener=SystemBrowser(),
            clipboard=SystemClipboard(),
            editing=ShopEditing(store=FileShopBook(), opener=SystemBrowser()),
        ),
        updates=UpdateService(
            GitHubReleases(), __version__, platform_key_for(sys.platform)
        ),
        backups=backup_file.backups(),
        leave=leave,
        note=note,
    )
    # Owned by the window, so it lives exactly as long as there is music to
    # pause; a move of the output pauses it and says so.
    devices.setParent(window)
    devices.settling.connect(window.output_settling)
    devices.changed.connect(window.output_moved)
    # The devices to choose from, read from the system here, where
    # infrastructure may be reached; the list follows every change to them
    # with no relaunch (`OUTPUTS.md` FR-O13).
    window.start_choosing_outputs(devices.outputs)
    devices.listed.connect(window.outputs_changed)
    # The device going, told by the feeder the moment its write fails, which
    # is before the system says so; the signal carries it to the window's
    # thread (RADIO.md FR-R83).
    engine.when_interrupted(window.device_lost.emit)
    return window
