"""Opening an album under the sleeves, then finding it again after a reload.

Split from `viewing.py`, which chooses how the library is shown, once that file
reached the line cap's edge: which album the pane holds, which track it opens
on and how it survives a rescan building every album afresh is a concern of
its own.
"""

from __future__ import annotations

from PySide6.QtCore import QModelIndex, Qt

from stellody.domain.album import Album
from stellody.domain.track import Track
from stellody.ui.playing_mark import handle_for

DECORATION = Qt.ItemDataRole.DecorationRole


class OpeningAlbums:
    """The window's half of the album opened under the sleeves."""

    def open_album_at(self, where: QModelIndex) -> None:
        """Show this album under the grid, unless it is the one already on.

        Reopening the album already open would put the highlight back on its
        first track, undoing whatever the listener had chosen since; a press
        and the selection change it causes both arrive, so this is asked twice
        for one gesture.
        """
        if where == self._shown_index and self._shown_album is not None:
            return
        album = self._model.album_at(where)
        if album is None:
            self.close_album()
            return
        self._shown_album = album
        self._shown_index = where
        self._album_pane.show_album(album, where, self._model.data(where, DECORATION))
        self._point_at_what_is_in_hand()
        self.show_album_rating()
        self._album_pane.setVisible(True)
        # Now the pane has its room, not before: see `scroll_settled`.
        self._grid.scroll_settled(where)
        self._ring_open(where.row())

    def _point_at_what_is_in_hand(self) -> None:
        """Open on the track in hand, where the album just opened holds it.

        Reported by Oliver on 2026-09-17 and reproduced offscreen the same
        day: pausing on the third track, rolling the pane up and back down,
        then pressing play started the album from the top. An album opens with
        the highlight on its first track and the play button means the
        highlighted track, so the pane coming back had thrown away where the
        listener was.

        Only the album in hand is affected. Any other opens on its first
        track exactly as before, which is what keeps the rule that picking a
        second album and pressing play starts THAT album.
        """
        handle = handle_for(self._transport.album, self._transport.current)
        if handle is None:
            return
        where = self._model.index_for_handle(handle)
        if where.isValid():
            self._album_pane.show_track(where)

    def show_pane_cover(self, key: str) -> None:
        """Put a sleeve on the open album once it has actually been read.

        The pane takes its sleeve as it opens, which a search does before any
        cover can have arrived. Ignored for every album but the open one, so a
        library reading its way down the grid does not repaint the pane.
        """
        album = self._shown_album
        if album is None or album.identity.art_key != key:
            return
        self._album_pane.show_cover(self._model.cover_for(key))

    def pane_state(self) -> tuple[Album, Track | None] | None:
        """The album the pane is showing and the track chosen in it."""
        album = self._shown_album
        if album is None:
            return None
        return album, self._model.track_at(self._album_pane.current_index())

    def restore_pane(self, was_open: tuple[Album, Track | None] | None) -> None:
        """Put the pane back on the album it held, with the track it held.

        It shuts only where that album is no longer among the sleeves, since
        there is then no row anywhere to root it at.
        """
        if was_open is None:
            return
        album, track = was_open
        where = self._album_index(album)
        if not where.isValid():
            self.close_album()
            return
        # Shut first, because opening the album it believes is already open
        # does nothing; what it believes is a row that has been replaced.
        self.close_album()
        self.open_album_at(where)
        if track is None:
            return
        # A rescan builds every track afresh as well, so the one that was
        # chosen may not be findable even though its album is. Opening the
        # album has already left the highlight on its first track, which is
        # better than clearing it to nothing.
        at = self._model.index_for(track)
        if at.isValid():
            self._album_pane.columns[0].setCurrentIndex(at)

    def _album_index(self, album: Album) -> QModelIndex:
        """Where this album sits now; an invalid index when it is not shown.

        By the album's identity rather than by the object, because a rescan
        builds every album afresh: the same album comes back as a different
        object and the pane would shut for no reason a listener could see.
        """
        return self.index_of_key(album.identity.key)

    def index_of_key(self, key: str) -> QModelIndex:
        """Where the album with that identity sits now; invalid where none is.

        The one place a row is found by identity, so the pane and whatever
        else has to survive a rebuilt library ask the same question.
        """
        for row in range(self._model.rowCount(QModelIndex())):
            where = self._model.index(row, 0, QModelIndex())
            found = self._model.album_at(where)
            if found is not None and found.identity.key == key:
                return where
        return QModelIndex()
