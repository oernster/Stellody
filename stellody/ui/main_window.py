"""The main window: menus, the album tree and the scan it is fed from."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
)

from stellody.application.artwork import AlbumArt
from stellody.application.backing_up import Backups
from stellody.application.choosing_covers import ChooseCover
from stellody.application.compilation_cost import CompilationCost
from stellody.application.discovering import Discovery
from stellody.application.discovery_ports import DiscoveryResults, GenreMemory
from stellody.application.editing import TagEditing
from stellody.application.expanding import Expansion
from stellody.application.listening import ListeningLog
from stellody.application.loading import LoadLibrary
from stellody.application.pictures import Pictures
from stellody.application.ports import SettingsStore
from stellody.application.radio_service import RadioService
from stellody.application.repairs import Repairs
from stellody.application.shapes import TrackShapes
from stellody.application.shopping import Shopping
from stellody.application.transport import Transport
from stellody.application.updates import UpdateService
from stellody.domain.health import LibraryIssue
from stellody.shared.version import APP_NAME
from stellody.ui import hover_paint, ring_order, standing_in
from stellody.ui.album_opening import OpeningAlbums
from stellody.ui.appearance import Appearance
from stellody.ui.choosing import Choosing
from stellody.ui.choosing_outputs import ChoosingOutputs
from stellody.ui.covering import Covering
from stellody.ui.discovering import Discovering, WriteDiscovery
from stellody.ui.editing_tags import EditingTags
from stellody.ui.expanding import ExpandToggle
from stellody.ui.filtering import Filtering
from stellody.ui.geometry import Geometry
from stellody.ui.keeping_backups import KeepingBackups
from stellody.ui.leaving import Leaving
from stellody.ui.maximising import Maximising
from stellody.ui.menu_bar import RingedMenuBar
from stellody.ui.menu_mirrors import MenuMirrors
from stellody.ui.menus import Menus
from stellody.ui.models import AlbumTreeModel
from stellody.ui.now_playing import NowPlaying
from stellody.ui.picturing import Picturing
from stellody.ui.placing import KeepingPlace
from stellody.ui.playing import TRANSPORT_POLL_MS, Playing
from stellody.ui.position_bar import PositionBar
from stellody.ui.radio_favourites import RadioFavourites
from stellody.ui.radio_filtering import RadioFiltering
from stellody.ui.radio_listening import RadioListening
from stellody.ui.radio_mode import RadioMode
from stellody.ui.radio_output import RadioOutput
from stellody.ui.radio_own_stations import RadioOwnStations
from stellody.ui.radio_stations import RadioStations
from stellody.ui.rating import Rating
from stellody.ui.scanning import Scanning
from stellody.ui.searching import Searching
from stellody.ui.settings_keys import (
    FALSE,
    SETTING_DESCENDING,
    SETTING_ROOT,
    TRUE,
)
from stellody.ui.shape_worker import ShapeRunner
from stellody.ui.shortfall import ShowingShortfall
from stellody.ui.showing_shapes import ShowingShapes
from stellody.ui.showing_spectrum import ShowingSpectrum
from stellody.ui.strips import build_bottom_tray, build_top_tray
from stellody.ui.switches import Switches
from stellody.ui.transport_menu import TransportMenu
from stellody.ui.update_check import UpdateCheckController
from stellody.ui.viewing import Viewing
from stellody.ui.window_parts import (
    application_icon,
    build_body,
    build_progress,
    build_tray,
    build_tree,
    neutral_holder,
)
from stellody.ui.worker import ScanRunner, ScanSession

# The size the window opens at when nothing has been remembered, which is a
# first run and a stored value that is not a number. Widened by a tenth again,
# so the library gets the extra room rather than the strips: what the strips
# need is a floor the window is checked against, never the size it opens at.
# A window this wide is clamped to whatever screen it opens on, so a narrower
# monitor gets the screen rather than a window running off the edge of it.
WINDOW_WIDTH_PX = 1791
WINDOW_HEIGHT_PX = 864


class MainWindow(
    Scanning,
    Searching,
    Filtering,
    Discovering,
    ShowingShortfall,
    Playing,
    Switches,
    ChoosingOutputs,
    NowPlaying,
    TransportMenu,
    Choosing,
    EditingTags,
    ShowingShapes,
    ShowingSpectrum,
    Menus,
    MenuMirrors,
    Rating,
    Geometry,
    Maximising,
    Leaving,
    KeepingBackups,
    Covering,
    Appearance,
    Viewing,
    OpeningAlbums,
    RadioMode,
    RadioListening,
    RadioStations,
    RadioOutput,
    RadioFavourites,
    RadioOwnStations,
    RadioFiltering,
    Picturing,
    KeepingPlace,
    QMainWindow,
):
    """Stellody's window: a library, a menu bar and a status line."""

    # The engine's word that a stream's device went away, said on its feeder's
    # thread and heard on this one (`composition.py`, RADIO.md FR-R83).
    device_lost = Signal()

    def __init__(
        self,
        scan_session: ScanSession,
        loader: LoadLibrary,
        transport: Transport,
        settings: SettingsStore,
        shapes: TrackShapes | None = None,
        listening: ListeningLog | None = None,
        art: AlbumArt | None = None,
        chooser: ChooseCover | None = None,
        updates: UpdateService | None = None,
        repairs: Repairs | None = None,
        tag_editing: TagEditing | None = None,
        pictures: Pictures | None = None,
        discovery: Discovery | None = None,
        write_discovery: WriteDiscovery | None = None,
        discovery_results: DiscoveryResults | None = None,
        expansion: Expansion | None = None,
        shopping: Shopping | None = None,
        compilation_cost: CompilationCost | None = None,
        genre_memory: GenreMemory | None = None,
        backups: Backups | None = None,
        leave: Callable[[], None] | None = None,
        note: Callable[[str], None] | None = None,
        # Why exclusive output is not on offer here; empty where it is. A
        # VALUE rather than the platform question, because the UI may not
        # reach into infrastructure to ask one: `infrastructure/output.py`
        # answers it and the composition root carries the answer in.
        exclusive_refusal: str = "",
        radio: RadioService | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        # Put in place before anything else can ask for one. Qt makes a plain
        # menu bar the first time `menuBar()` is called, so a later
        # `setMenuBar` leaves that first one orphaned in the window: the
        # stylesheet then hands the ring colour to a bar that has no such
        # property and Qt says so on every theme change.
        self.setMenuBar(RingedMenuBar(self))
        # Where the window writes down what happened to it. Injected because
        # the UI may not reach into infrastructure; a window given none keeps
        # its own counsel, which is what every test wants.
        self._note = note or standing_in.say_nothing
        # How the application is put down. Injected so a test can watch it
        # happen without the test run quitting itself; the running
        # application's own quit when nobody supplies one.
        self._leave = leave
        self._scan_session = scan_session
        self._exclusive_refusal = exclusive_refusal
        # Built at the end of __init__, once there is a window to sit over.
        # A window given no service never checks and never offers, which is
        # what every test that is about something else wants.
        self._update_service = updates
        self._updates = None
        # A window without one still runs; it just has nothing to remember.
        self._listening = listening or ListeningLog(standing_in.ForgetfulStore())
        self._loader = loader
        # A window given none offers no repairs at all, so both buttons stay
        # disabled: the same shape as a window with no cover chooser.
        self._repairs = repairs
        self._transport = transport
        # The one thing here that is set rather than injected: the transport
        # is built before the window that can turn a track into its album.
        transport.report_plays_to(self.count_play)
        self._settings = settings
        self._issues: tuple[LibraryIssue, ...] = ()
        self._quitting = False
        self._started = False
        self._runner = ScanRunner(self)
        self._shapes = shapes
        self._shape_shown = None
        self._shape_runner = ShapeRunner(shapes, self) if shapes is not None else None
        self._model = AlbumTreeModel(self, listening=self._listening)
        self._neutral = neutral_holder(self)

        self.setWindowTitle(APP_NAME)
        self.resize(WINDOW_WIDTH_PX, WINDOW_HEIGHT_PX)
        icon = application_icon()
        if icon is not None:
            self.setWindowIcon(icon)
        self._tree = build_tree(self, self._model)
        # Parented to the tree, so what keeps the arrow honest lives exactly
        # as long as the rows it reads. Named here because the View menu
        # opens and shuts everything through it rather than through the tree.
        self.expanding = ExpandToggle(self._tree, self._tree.header())
        self.start_covering(art)
        self.start_choosing(chooser)
        self.start_editing_tags(tag_editing)
        self.start_searching()
        self.start_filtering()
        self.start_discovering(
            discovery,
            write_discovery,
            discovery_results,
            expansion,
            shopping,
            self._note,
            compilation_cost=compilation_cost,
            genre_memory=genre_memory,
        )
        self.start_keeping_place()
        self.start_keeping_backups(backups)
        self._help_menu = self._build_help_menu()
        self._tray = build_top_tray(self)
        self.show_discovery_offer()
        self._position_bar = PositionBar(self, seek=self.seek_to)
        self._bottom_tray = build_bottom_tray(self)
        # The strip owns it; the window keeps the name it is reached by, so
        # nothing else has to know which tray it was put in.
        self._visualiser = self._bottom_tray.visualiser
        # The library shares its place with Radio mode's area (RADIO.md 14).
        self.setCentralWidget(
            build_body(
                self,
                self._tray,
                self.start_radio_mode(self.start_viewing(), radio),
                self._position_bar,
                self._bottom_tray,
            )
        )
        # After the body, since the surface joins the holder the body placed.
        self.start_picturing(pictures)
        # After the body, since the open album's columns are built with it.
        self.start_rating()
        self._progress = build_progress(self)
        self.statusBar().addPermanentWidget(self._progress)
        # The tray places it beside the discovery bars; this owns what it says.
        self._shortfall_button = self._tray.unanswered_button
        self.start_shortfall(self._shortfall_button)
        # Before the appearance is applied, since that is what gives the mark
        # its colour; beside the others, since what is playing outlives any
        # sentence along the foot just as the shortfall does.
        self.start_now_playing()
        # Before the ring is stated, since the bar is its first stop and Qt
        # has nothing to put in a chain until the menus exist.
        self._build_menus()
        self._set_ring_order()
        self._wire_the_arrows()
        self._notification = build_tray(self, icon)
        self._apply_theme(self.theme_mode)
        self._model.set_descending(self._flag(SETTING_DESCENDING))
        # The track the highlight was last moved to, so the library follows
        # the transport on a change rather than on every poll.
        self._followed: str | None = None
        self.wire_tree()
        self.restore_volume()
        self.restore_switches()
        self.restore_view()
        # Said here rather than left to the first scan: a window that has never
        # been pointed at any music has nothing to rescan, so both places the
        # errand is offered from start out saying so.
        self._set_rescan_enabled(True)
        self.start_watching()
        self.restore_geometry(QSize(WINDOW_WIDTH_PX, WINDOW_HEIGHT_PX))
        self._tree.selectionModel().currentChanged.connect(self._on_selection)
        self.device_lost.connect(self.output_lost)
        self._transport_timer = QTimer(self)
        self._transport_timer.timeout.connect(self._poll_transport)
        self._transport_timer.start(TRANSPORT_POLL_MS)
        self._show_transport()
        if self._shape_runner is not None:
            self._shape_runner.ready.connect(self._on_shape)
        self._runner.progressed.connect(self._on_progress)
        self._runner.completed.connect(self._on_completed)
        self._runner.failed.connect(self._on_failed)
        self._start_update_checks()

    def _start_update_checks(self) -> None:
        """Attach the update check, once there is a window for it to sit over.

        Last of all, because the controller starts a timer as it is built and
        the answer it eventually brings back wants a window to open a dialog
        over. A window given no service is left without one entirely rather
        than with a controller that would check nothing.
        """
        if self._update_service is None:
            return
        self._updates = UpdateCheckController(
            self._update_service,
            self._settings.get_setting,
            self._settings.set_setting,
            self,
        )

    def _wire_the_arrows(self) -> None:
        """Give the keys their jobs; redraw what a popup leaves ringed."""
        self._arrows, self._space = ring_order.wire_the_arrows(self)
        self._leave_repaints = hover_paint.LeaveRepaints(self)

    def _set_ring_order(self) -> None:
        """Pin Tab to reading order; `ring_order` states what that is."""
        ring_order.state_ring_order(self)

    @property
    def library_root(self) -> str:
        """The music folder Stellody was last pointed at."""
        return self._settings.get_setting(SETTING_ROOT, "")

    def _flag(self, key: str, default: str = FALSE) -> bool:
        """A stored boolean setting.

        The default matters for a setting written by a version that did not
        have it: a library scanned before the finished marker existed is a
        finished one, not an interrupted one.
        """
        return self._settings.get_setting(key, default) == TRUE

    def showEvent(self, event) -> None:
        """Start with nothing highlighted, so no menu drops open on launch.

        Every appearance is written down with the frames that led to it. A
        window coming up unbidden is the fault under investigation; the stack
        is what names the door it came through, even when the door is one
        nobody thought to watch.
        """
        super().showEvent(event)
        self._note(
            f"window shown, first time: {not self._started} <- {standing_in.trail()}"
        )
        if not self._started:
            self._started = True
            self.fit_on_screen()
            self._neutral.setFocus(Qt.FocusReason.OtherFocusReason)

    def hideEvent(self, event) -> None:
        """Note the window going away, so the log has both halves."""
        super().hideEvent(event)
        self._note("window hidden")
