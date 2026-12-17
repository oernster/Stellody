"""The Taste profiles button and what it lifts. FR-D87 to FR-D92, FR-D96 to FR-D102.

Built on the dialog that lays it out, as the queue switches are built on the
bottom strip: this owns the button, its list and the two questions it asks,
while the dialog says where it goes. Three dialogs carry one: Discover (beside
Select all) plus both genre choosers (beside Clear). Each reads the one setting
afresh, so a profile saved or deleted in any of them is so in all.

The button lifts the saved profiles alphabetically, each a row with its own
delete button on the left then its name (`taste_list.py`). Choosing a name puts
that profile's selection back; deleting one asks first, naming it. With nothing
saved the button is disabled, which wears the red ring every disabled control
wears.

The two questions arrive as callables, so a test answers them rather than a
person: the name to save under (None for Not now) and a yes or no.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from PySide6.QtCore import QSize
from PySide6.QtWidgets import QPushButton, QWidget

from stellody.domain.including import OWN_ALBUMS
from stellody.domain.release_years import ReleaseYears
from stellody.domain.taste import (
    TasteProfile,
    holding,
    holding_filter,
    named,
    same_genres,
    saved,
    without,
)
from stellody.shared import resources
from stellody.ui.dialogs import said_yes, wearing
from stellody.ui.taste_list import TasteList
from stellody.ui.taste_prompt import Answer, Updating, asked_name
from stellody.ui.taste_store import TasteStore

TASTE_LABEL = "Taste profiles"
TASTE_ICON = "taste-profiles.png"
DELETE_TITLE = "Delete taste profile"
DELETE_ASK = "Delete the taste profile “{name}”? Nothing ticked changes."
REPLACE_TITLE = "Replace taste profile"
REPLACE_ASK = "A taste profile called “{name}” is already saved. Replace it?"
UPDATE_TITLE = "Update taste profile"
UPDATE_ASK = "Update the taste profile “{name}” to this selection?"

# Asked with the genres, the names saved and the one suggested for updating.
NameFor = Callable[[tuple[str, ...], tuple[str, ...], str | None], Answer]
Ask = Callable[[str, str], bool]
# What a saved profile becomes when it is updated to the selection.
Updated = Callable[[TasteProfile], TasteProfile]


class TasteControls:
    """The button, its list and the saving and deleting behind them."""

    def __init__(
        self,
        parent: QWidget,
        store: TasteStore | None,
        put_back: Callable[[TasteProfile], None],
        icon_px: int,
        name_for: NameFor | None = None,
        ask: Ask | None = None,
    ) -> None:
        self._store = store
        self._name_for = name_for or (
            lambda genres, names, suggested: asked_name(
                parent, genres, names, suggested
            )
        )
        self._ask = ask or (lambda title, text: said_yes(parent, title, text))
        # The name of the profile last put back here: the one a changed
        # selection is most likely refining. FR-D102.
        self._chosen: str | None = None
        self.button = wearing(
            QPushButton(TASTE_LABEL, parent), resources.find_asset(TASTE_ICON)
        )
        self.button.setIconSize(QSize(icon_px, icon_px))

        def chosen(profile: TasteProfile) -> None:
            self._chosen = profile.name
            put_back(profile)

        self.list = TasteList(parent, chosen, self.delete)
        self.button.clicked.connect(lambda: self.list.open_above(self.button))
        self.refresh()

    def profiles(self) -> tuple[TasteProfile, ...]:
        """What is saved, read afresh; none where nothing keeps them."""
        return () if self._store is None else self._store.profiles()

    def refresh(self) -> None:
        """Rebuild the list from what is saved; disable the button over none."""
        profiles = self.profiles()
        self.button.setEnabled(bool(profiles))
        self.list.fill(profiles)

    def offer(self, selection: TasteProfile) -> None:
        """On Find: offer to save a selection no profile holds yet. FR-D90.

        Updated, a profile takes the whole selection under its own name.
        """
        self._offer(
            selection,
            lambda profiles: holding(profiles, selection),
            lambda kept: replace(selection, name=kept.name),
        )

    def offer_filter(self, genres: tuple[str, ...], years: ReleaseYears) -> None:
        """On a filter's press: offer to save genres and years no profile
        holds. FR-D98.

        Saved with the Include boxes a first Discover opens on, since a filter
        asks nothing about what to include; updated, a profile keeps its own
        Include boxes for the same reason and takes the genres and years.
        """
        self._offer(
            TasteProfile("", genres, OWN_ALBUMS, years),
            lambda profiles: holding_filter(profiles, genres, years),
            lambda kept: replace(kept, genres=genres, years=years),
        )

    def _offer(
        self,
        selection: TasteProfile,
        held: Callable[[tuple[TasteProfile, ...]], TasteProfile | None],
        updated: Updated,
    ) -> None:
        """Ask for a name unless `held` finds the selection already kept.

        A name already taken is replaced (a saved profile updated) only
        once that is confirmed; refused, the offer is made again (FR-D91,
        FR-D102).
        """
        if self._store is None or not selection.genres:
            return
        if held(self.profiles()) is not None:
            return
        while True:
            profiles = self.profiles()
            names = tuple(profile.name for profile in profiles)
            answer = self._name_for(
                selection.genres, names, self._suggested(profiles, selection)
            )
            if answer is None:
                return
            if isinstance(answer, Updating):
                # Offered from the names just read, so it is among them.
                title, ask = UPDATE_TITLE, UPDATE_ASK
                taken = next(p for p in profiles if p.name == answer.name)
                kept = updated(taken)
            else:
                title, ask = REPLACE_TITLE, REPLACE_ASK
                taken = named(profiles, answer)
                kept = replace(selection, name=answer)
            if taken is None or self._ask(title, ask.format(name=taken.name)):
                self._store.keep(saved(profiles, kept.name, kept))
                self.refresh()
                return

    def _suggested(
        self, profiles: tuple[TasteProfile, ...], selection: TasteProfile
    ) -> str | None:
        """The profile to offer updating: the one last put back here while it
        is still saved; else one holding the same genres; else none. FR-D102.
        """
        last = named(profiles, self._chosen) if self._chosen is not None else None
        if last is not None:
            return last.name
        for profile in profiles:
            if same_genres(profile.genres, selection.genres):
                return profile.name
        return None

    def delete(self, name: str) -> None:
        """Remove the profile going by this name, once that is confirmed. FR-D92."""
        if self._store is None:
            return
        if self._ask(DELETE_TITLE, DELETE_ASK.format(name=name)):
            self._store.keep(without(self.profiles(), name))
            self.refresh()
