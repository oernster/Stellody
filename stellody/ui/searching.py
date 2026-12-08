"""Narrowing what is on screen to what somebody typed.

The filter itself is pure and lives in the domain. This is the half that holds
what a load or a scan produced, hands the phrase to it, then puts the answer
in front of somebody.

**What arrives is remembered whole.** A search narrows a copy, so clearing the
box restores the library without reading a single file and without asking the
store for anything.

**The filter goes first.** A phrase searches what the filter left, so typing
while a filter is on searches what is on screen; asking them the other way
round would let a phrase produce albums the filter had just excluded.

**An album is kept whole.** A phrase that hits one track keeps every track, so
the album reads the way it always does. The track it hit is selected as though
it were about to play, then its row is flashed to take the eye to it.
"""

from __future__ import annotations

from PySide6.QtCore import QModelIndex

from stellody.application.artwork import AlbumArtSources
from stellody.domain.album import Album, lossless_rates
from stellody.domain.searching import (
    AlbumText,
    Found,
    Search,
    hidden,
    narrowed,
    prepared,
)
from stellody.domain.track import Track
from stellody.ui.flashing import RowFlash
from stellody.ui.results_words import counted
from stellody.ui.theme import palette_for

# Said while a phrase matches albums the filter took away. Reported by Oliver
# on 2026-12-08: an untagged album has no genre, so a genre filter left on
# from earlier hid it from every phrase, while the button being down said
# nothing to somebody looking at an empty answer.
FILTER_HIDES = 'The filter is hiding {albums} "{phrase}"'
ONE_MATCH = "album that matches"
SEVERAL_MATCH = "albums that match"


def filter_hides(count: int, phrase: str) -> str:
    """What the bar says about matches the filter is keeping off screen."""
    return FILTER_HIDES.format(
        albums=counted(count, ONE_MATCH, SEVERAL_MATCH), phrase=phrase.strip()
    )


class Searching:
    """The narrowing half of the window."""

    def start_searching(self) -> None:
        """Begin holding the whole library, with nothing asked of it."""
        self._all_albums: tuple[Album, ...] = ()
        # What a sound device is judged against while no song is in hand;
        # see `Switches.follow_song`. Worked out per load, not per refresh.
        self._library_rates: frozenset[int] = frozenset()
        self._prepared: tuple[AlbumText, ...] = ()
        self._search = Search()
        self._flash = RowFlash(self._model, self)
        # The words last put on the bar about hidden matches, so taking them
        # away never takes away anybody else's.
        self._hidden_said = ""

    def show_library(
        self, albums: tuple[Album, ...], art: tuple[AlbumArtSources, ...]
    ) -> None:
        """Take what a load or a scan produced, then show it as asked.

        Normalising the text is done here, once, rather than on every
        keystroke: measured over 8,450 tracks, it is 10.2 milliseconds against
        about 1.3 for the pass that uses it; the answer cannot change between
        keystrokes.

        Where the covers are read from is said here too, for the same reason
        and once for the same whole library. A load or a scan is the only
        thing that can change it; narrowing to a phrase changes which albums
        are on screen and nothing whatever about their sleeves.
        """
        self._all_albums = albums
        self._library_rates = lossless_rates(albums)
        self._prepared = prepared(albums)
        self.show_art(art)
        self._narrow()

    def toggle_search(self) -> None:
        """Open the box, else close it, which restores the whole library.

        Closing clears the box, which reports an empty phrase like any other
        change, so nothing here has to undo the narrowing by hand.
        """
        self._tray.set_searching(not self._tray.searching)

    def search_changed(self, phrase: str) -> None:
        """Narrow to what has been typed so far."""
        self._search = Search(phrase=phrase)
        self._narrow()

    def _asked(self) -> tuple[AlbumText, ...]:
        """The albums the filter leaves, which is what a phrase is asked of."""
        return self.filtered(self._prepared)

    def search_again(self) -> None:
        """Ask the phrase once more, for one that has already answered.

        Somebody who has moved on since it answered, to another track or
        another album, has nothing they can type to get back: the phrase in
        the box is already the one they want, so asking again would mean
        clearing it first. Pressing Return in the box asks it as it stands.

        Only the pointing is redone. The phrase has not changed, so neither
        can the rows; replacing them would be a reset with nothing behind it.
        """
        asked = self._asked()
        self._point_at(narrowed(asked, self._search))
        self._say_hidden(hidden(self._prepared, asked, self._search), again=True)

    def _narrow(self) -> None:
        """Show the albums that survive the phrase and nothing else.

        Whatever was open under the sleeves is put back afterwards, which
        cannot be done by leaving it alone: replacing every row leaves the
        pane rooted at an index that no longer means that album, so it
        re-roots on the whole library and lists it down BOTH columns. Keeping
        it open is done by opening it again.
        """
        asked = self._asked()
        found = narrowed(asked, self._search)
        albums = tuple(one.album for one in found)
        was_open = self.pane_state()
        self._model.set_albums(albums)
        if not self._point_at(found):
            self.restore_pane(was_open)
        self._say_hidden(hidden(self._prepared, asked, self._search))

    def quiet_hidden(self) -> None:
        """Take the pulse and the words away, whatever the phrase says.

        Radio mode does this on entry: its Filter button narrows stations, so
        a pulse or a sentence about the library's filter would point at the
        wrong thing (RADIO.md FR-R68).
        """
        self._say_hidden(0)

    def _say_hidden(self, count: int, again: bool = False) -> None:
        """Say what the filter is keeping from the phrase; else unsay it.

        Held on the bar rather than timed out, since it stays true for as long
        as the phrase and the filter do. Only its own words are cleared.

        The filter button pulses when matches first go missing, then again on
        Return, which is somebody asking once more. Not on every keystroke:
        typing on would keep it flashing for as long as anybody typed.
        """
        bar = self.statusBar()
        pulse = self._tray.filter_pulse
        if count:
            if again or not self._hidden_said:
                pulse.start()
            self._hidden_said = filter_hides(count, self._search.phrase)
            bar.showMessage(self._hidden_said)
            return
        if pulse.running:
            pulse.stop()
        if self._hidden_said and bar.currentMessage() == self._hidden_said:
            bar.clearMessage()
        self._hidden_said = ""

    def _point_at(self, found: tuple[Found, ...]) -> bool:
        """Select and flash the first track the phrase hit; True when it did.

        The first rather than all of them: a flash is a place to look;
        several at once is a page of flashing rather than a pointer. A phrase
        that hit nothing leaves whatever was open where it was.
        """
        self._flash.stop()
        for one in found:
            if one.tracks:
                self._show_track(one.tracks[0])
                return True
        return False

    def _show_track(self, track: Track) -> None:
        """Open whichever view is showing, put the highlight on the track,
        then flash its row."""
        where = self._model.index_for(track)
        if not where.isValid():
            return
        if self.showing_covers:
            self._open_sleeve(where)
        else:
            self._tree.setCurrentIndex(where)
            # Scrolling to the row is what opens every level above it, which a
            # multi-disc album needs since its tracks sit under a disc.
            # Measured: scrolling alone leaves both the disc and the album
            # open, where expanding the parent alone leaves the album shut.
            self._tree.scrollTo(where)
        self._flash.start(where, palette_for(self.theme_mode).found)

    def _open_sleeve(self, where: QModelIndex) -> None:
        """Open the album under the grid, with the highlight on the track.

        Picking the sleeve is what opens the pane; opening it leaves the
        highlight on the album's first track, so the track that was actually
        hit is chosen afterwards rather than before.
        """
        album = where
        while album.parent().isValid():
            album = album.parent()
        self._grid.setCurrentIndex(album)
        self._album_pane.columns[0].setCurrentIndex(where)
