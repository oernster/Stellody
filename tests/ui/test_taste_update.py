"""Updating a saved taste profile instead of saving a new one. FR-D102.

Reported by Oliver on 2026-12-17: a profile put back, then years set and Find
pressed, could only be saved under a new name; the one it refined stayed as it
was. The questions are answered as `taste_support` says.
"""

from __future__ import annotations

import pytest
from taste_support import Answers, answering, stored
from tray_support import RememberingStore

from stellody.domain.including import Including
from stellody.domain.release_years import ReleaseYears
from stellody.domain.taste import TasteProfile
from stellody.ui.discovery_dialog import DiscoveryDialog
from stellody.ui.filter_dialog import FilterDialog
from stellody.ui.taste_controls import UPDATE_ASK
from stellody.ui.taste_list import NAME_COLUMN
from stellody.ui.taste_prompt import SaveTasteDialog, Updating
from stellody.ui.taste_store import TasteStore

DANCE = TasteProfile("Dance", ("Dance", "Techno"))
JAZZ = TasteProfile("Jazz", ("Jazz",))
RECENT = ReleaseYears(2024, 2026)


@pytest.fixture
def answers(monkeypatch: pytest.MonkeyPatch) -> Answers:
    return answering(monkeypatch)


def _discover(store: TasteStore, started: list) -> DiscoveryDialog:
    return DiscoveryDialog(start=lambda *run: started.append(run), taste=store)


def _put_back(dialog, name: str) -> None:
    """Choose the profile going by this name from the dialog's list."""
    for _, button in dialog.taste.list.rows:
        if button.text() == name:
            button.click()
            return
    raise AssertionError(f"no profile called {name}")


class TestOnFind:
    def test_a_profile_put_back_then_given_years_is_suggested(self, answers):
        dialog = _discover(stored(JAZZ, DANCE), [])
        _put_back(dialog, "Dance")
        dialog.years.put(RECENT)
        dialog.find_button.click()
        assert answers.updatable == [(("Dance", "Jazz"), "Dance")]

    def test_updating_it_keeps_its_name_and_takes_the_years(self, answers):
        started: list = []
        store = stored(JAZZ, DANCE)
        dialog = _discover(store, started)
        _put_back(dialog, "Dance")
        dialog.years.put(RECENT)
        answers.names = [Updating("Dance")]
        answers.yeses = [True]
        dialog.find_button.click()
        assert answers.asked == [UPDATE_ASK.format(name="Dance")]
        dance = [p for p in store.profiles() if p.name == "Dance"]
        assert dance == [TasteProfile("Dance", DANCE.genres, years=RECENT)]
        assert len(store.profiles()) == 2, "updated, not added"
        assert len(started) == 1, "the run starts after"

    def test_refusing_the_update_asks_again_and_not_now_keeps_it(self, answers):
        store = stored(DANCE)
        dialog = _discover(store, [])
        _put_back(dialog, "Dance")
        dialog.years.put(RECENT)
        answers.names = [Updating("Dance")]
        answers.yeses = [False]
        dialog.find_button.click()
        assert len(answers.offered) == 2, "No returns to the offer"
        assert store.profiles() == (DANCE,)

    def test_with_none_put_back_one_with_the_same_genres_is_suggested(self, answers):
        dialog = _discover(stored(JAZZ, DANCE), [])
        dialog.grid.set_chosen(DANCE.genres)
        dialog.years.put(RECENT)
        dialog.find_button.click()
        assert answers.updatable[0][1] == "Dance"

    def test_with_nothing_alike_none_is_suggested(self, answers):
        dialog = _discover(stored(JAZZ), [])
        dialog.grid.set_chosen(DANCE.genres)
        dialog.find_button.click()
        assert answers.updatable == [(("Jazz",), None)]

    def test_a_profile_put_back_then_deleted_is_not_suggested(self, answers):
        dialog = _discover(stored(JAZZ, DANCE), [])
        _put_back(dialog, "Jazz")
        answers.yeses = [True]
        dialog.taste.delete("Jazz")
        dialog.grid.set_chosen(DANCE.genres)
        dialog.years.put(RECENT)
        dialog.find_button.click()
        assert answers.updatable == [(("Dance",), "Dance")]


def test_a_filter_update_takes_genres_and_years_keeping_what_it_includes(
    answers,
) -> None:
    """A genre filter asks nothing about what to include. FR-D98, FR-D102."""
    wider = TasteProfile("Dance", DANCE.genres, Including(credits=True))
    settings = RememberingStore()
    TasteStore(settings).keep((wider,))
    dialog = FilterDialog(taste=TasteStore(settings))
    dialog.taste.list.rows[0][NAME_COLUMN].click()
    dialog.years.put(RECENT)
    answers.names = [Updating("Dance")]
    answers.yeses = [True]
    dialog.show_button.click()
    assert TasteStore(settings).profiles() == (
        TasteProfile("Dance", DANCE.genres, wider.including, RECENT),
    )


class TestTheOffer:
    def test_with_profiles_saved_it_offers_the_suggested_one(self, application):
        offer = SaveTasteDialog(DANCE.genres, None, ("Dance", "Jazz"), "Jazz")
        assert not offer.update_button.isHidden()
        assert offer.saved.currentText() == "Jazz"
        offer.update_button.click()
        assert offer.answer() == Updating("Jazz")

    def test_with_none_saved_there_is_nothing_to_update(self, application):
        offer = SaveTasteDialog(DANCE.genres)
        assert offer.update_button.isHidden()
        assert offer.saved.isHidden()

    def test_save_after_choosing_a_profile_saves_under_the_name(self, application):
        offer = SaveTasteDialog(DANCE.genres, None, ("Dance",), "Dance")
        offer.name.setText(" Late night ")
        offer.save_button.click()
        assert offer.answer() == "Late night"
