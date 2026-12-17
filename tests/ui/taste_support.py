"""The answers taste profiles' questions get in tests; a store to keep them.

The questions (a name to save under or a profile to update; a yes or no) are
answered by replacing the module's own functions, never by mocking Qt: what is
under test is what the dialog does with the answer.
"""

from __future__ import annotations

import pytest
from tray_support import RememberingStore

from stellody.domain.taste import TasteProfile
from stellody.ui import taste_controls
from stellody.ui.taste_store import TasteStore


class Answers:
    """The answers the questions will get, in order; also what was asked."""

    def __init__(self, names=(), yeses=()) -> None:
        self.names = list(names)
        self.yeses = list(yeses)
        self.asked: list[str] = []
        self.offered: list[tuple[str, ...]] = []
        # The names offered for updating and the one suggested, per offer.
        self.updatable: list[tuple[tuple[str, ...], str | None]] = []

    def name_for(self, _parent, genres, names=(), suggested=None):
        self.updatable.append((names, suggested))
        self.offered.append(genres)
        return self.names.pop(0) if self.names else None

    def said_yes(self, _parent, _title, text):
        self.asked.append(text)
        return self.yeses.pop(0) if self.yeses else False


def answering(monkeypatch: pytest.MonkeyPatch) -> Answers:
    """Answers standing in for both questions for the rest of the test."""
    made = Answers()
    monkeypatch.setattr(taste_controls, "asked_name", made.name_for)
    monkeypatch.setattr(taste_controls, "said_yes", made.said_yes)
    return made


def stored(*profiles: TasteProfile) -> TasteStore:
    """A store holding these profiles."""
    store = TasteStore(RememberingStore())
    store.keep(profiles)
    return store
