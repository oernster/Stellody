"""The window and the album the tray tests are driven against.

Shared by the tests for the switches, for the bottom strip and for the volume,
because each needs a real window over a store that remembers and a device that
records. Kept out of conftest so it stays visible at the point of use. Several
other window tests here define their own fixtures under the same names; one of
those quietly shadowing a shared one is harder to read than an import.

The picture helpers live here for the same reason. Both strips compose a
crossed icon at their own size and read it back at one common size, so the two
sides of any comparison are the same picture asked for the same way.
"""

from __future__ import annotations

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QLayout, QWidget
from recording_player import RecordingPlayer

from stellody.application.loading import LoadLibrary
from stellody.application.scan import ScanLibrary
from stellody.application.transport import Transport
from stellody.domain.album import Album
from stellody.domain.identity import AlbumIdentity
from stellody.domain.overrides import AlbumEdit, Override
from stellody.domain.track import CD_SAMPLE_RATE, Track, TrackSource
from stellody.shared import resources
from stellody.ui.bottom_tray import BOTTOM_ICON_PX
from stellody.ui.icons import plain_icon, struck_through
from stellody.ui.main_window import MainWindow

ICON_PX = 30
# Wide enough that both outer groups of either strip have room to take an
# equal share of what is spare.
WIDE_STRIP_PX = 1800
# One pixel of rounding where the width is odd; no more than that.
CENTRE_SLACK_PX = 1


def track(number: int) -> Track:
    """One ordinary track."""
    return Track(
        source=TrackSource(path=f"{number}.flac"),
        disc_number=1,
        track_number=number,
        title=f"Track {number}",
        artists=("Holst",),
        duration_ms=1000,
        sample_rate=CD_SAMPLE_RATE,
        bit_depth=16,
    )


def album() -> Album:
    """One album of two tracks."""
    return Album(
        identity=AlbumIdentity(album_artist="Holst", title="The Planets"),
        tracks=(track(1), track(2)),
    )


class RememberingStore:
    # Whatever anybody has stated about an album, kept as the real store
    # keeps it: a set that starts empty and grows only when something is said.
    stated_albums: tuple = ()

    """Enough of a store to answer a window, keeping what it is told."""

    def __init__(self, settings: dict[str, str] | None = None) -> None:
        self.settings = dict(settings or {})
        self.accepted: tuple[Override, ...] = ()

    def all_overrides(self) -> tuple[Override, ...]:
        """Nothing accepted, which is what a library nobody has touched holds."""
        return self.accepted

    def accept_overrides(self, accepted: tuple[Override, ...]) -> None:
        """Keep what was accepted, so a test can read it back."""
        self.accepted = self.accepted + accepted

    def discard_overrides(self, unwanted: tuple[Override, ...]) -> None:
        """Drop pins by what they apply to, the value not being part of it."""
        dropped = {(item.album, item.path, item.field) for item in unwanted}
        self.accepted = tuple(
            item
            for item in self.accepted
            if (item.album, item.path, item.field) not in dropped
        )

    def all_album_edits(self) -> tuple[AlbumEdit, ...]:
        return self.stated_albums

    def state_album_edits(self, stated: tuple[AlbumEdit, ...]) -> None:
        self.stated_albums = self.stated_albums + tuple(stated)

    def discard_album_edits(self, unwanted: tuple[AlbumEdit, ...]) -> None:
        dropped = {(item.folder, item.field) for item in unwanted}
        self.stated_albums = tuple(
            item
            for item in self.stated_albums
            if (item.folder, item.field) not in dropped
        )

    def load_folders(self) -> tuple:
        """Nothing remembered."""
        return ()

    def file_signatures(self) -> dict:
        """Nothing on record."""
        return {}

    def save_folder(self, record) -> None:
        """Never called here."""

    def mark_absent(self, seen_paths) -> int:
        """Nothing went missing."""
        return 0

    def get_setting(self, key: str, default: str = "") -> str:
        """One stored setting."""
        return self.settings.get(key, default)

    def set_setting(self, key: str, value: str) -> None:
        """Store one setting."""
        self.settings[key] = value

    def close(self) -> None:
        """Nothing to release."""


def build(
    store: RememberingStore,
    player: RecordingPlayer,
    leave=None,
    chooser=None,
    shapes=None,
    repairs=None,
    discovery=None,
    radio=None,
) -> MainWindow:
    """A real window over a recording player, holding one album.

    The chooser is left out by default, because a window built without one
    offers no cover lookup at all: that is what lets every test here raise the
    transport menu with no network in the room. The repair service is left out
    for the same reason: a window without one offers no repairs, so both of its
    repair controls stay disabled.
    """

    def session():
        return ScanLibrary(None, None, None, store), store

    made = MainWindow(
        scan_session=session,
        loader=LoadLibrary(store),
        repairs=repairs,
        transport=Transport(player),
        settings=store,
        leave=leave,
        chooser=chooser,
        shapes=shapes,
        discovery=discovery,
        radio=radio,
    )
    made._model.set_albums((album(),))
    return made


def laid_out(layout: QLayout) -> list[QWidget]:
    """Every widget a layout holds, in the order it was laid out.

    Walks into the groups a strip is built from, so a test reading the order
    across a strip does not depend on how many layouts deep a control sits.
    """
    found: list[QWidget] = []
    for index in range(layout.count()):
        item = layout.itemAt(index)
        if item.widget() is not None:
            found.append(item.widget())
        elif item.layout() is not None:
            found.extend(laid_out(item.layout()))
    return found


def picture(button) -> QImage:
    """One button's icon as an image, so two states can be told apart.

    A QImage rather than its raw bytes: reading bits() off a chain of
    temporaries hands back a buffer whose owner is already gone, which was
    measured here as a comparison that passed alone and failed in sequence.
    """
    return button.icon().pixmap(ICON_PX, ICON_PX).toImage()


def rendered(icon) -> QImage:
    """One icon read at the size `picture` reads a button's at.

    Composed at the tray's own icon size, as that tray composes it, then read
    at the smaller size the helper uses, so the two sides of the comparison
    are the same picture asked for the same way.
    """
    return icon.pixmap(ICON_PX, ICON_PX).toImage()


def strip_plain(path) -> QImage:
    """A bottom-strip picture on its own."""
    return rendered(plain_icon(path))


def strip_struck(path) -> QImage:
    """The same picture crossed, composed as the bottom strip composes it."""
    return rendered(
        struck_through(path, resources.negative_icon_path(), BOTTOM_ICON_PX)
    )


def wears_the_dead_ring(button: QWidget, danger: str) -> bool:
    """Whether the rendered button wears the house red rounded rectangle.

    Read off the paint rather than the stylesheet, since a rule that does not
    reach the widget looks identical in the source to one that does. Each edge
    at its middle is the danger colour; the corner is transparent, which is
    what rounds it.
    """
    drawn = button.grab().toImage()
    width, height = drawn.width(), drawn.height()
    edges = (
        drawn.pixelColor(width // 2, 0),
        drawn.pixelColor(width // 2, height - 1),
        drawn.pixelColor(0, height // 2),
        drawn.pixelColor(width - 1, height // 2),
    )
    return (
        all(edge.name() == danger for edge in edges)
        and drawn.pixelColor(0, 0).alpha() == 0
    )
