"""The guide's section on finding music you do not own.

The one feature with a procedure rather than a button to press. It is the only
thing in this window that takes minutes, reaches outside the machine and then
hands somebody a second screen to act on, so naming its button explains nothing
on its own. What the guide owes here is the ORDER of it, which is what hovering
cannot tell anybody.

Its own module since 2026-09-13, when the guide reached the 381 to 400 danger
band: the procedure is a section with a clean edge, drawn with the pictures and
the words of the screens it walks through, read from those screens rather than
typed again here.
"""

from __future__ import annotations

from stellody.application.shopping import MOST_WITHOUT_ASKING
from stellody.application.values import DiscoveryStage
from stellody.domain.album_length import DEFAULT_FEWEST_TRACKS
from stellody.domain.genres import GENRES
from stellody.domain.series import NUMBER_WORDS
from stellody.shared import resources
from stellody.shared.version import APP_NAME
from stellody.ui.about_credits import NO_SHOP_AFFILIATION
from stellody.ui.dialogs import CLOSE_ICON
from stellody.ui.discovery_dialog import (
    FIND_LABEL,
    SELECT_ALL_ICON,
    SELECT_ALL_LABEL,
)
from stellody.ui.discovery_progress import STAGE_NAMES
from stellody.ui.fewest_field import FEWEST_LABEL
from stellody.ui.filter_controls import CANCEL_LABEL, CLEAR_LABEL
from stellody.ui.guide_pictures import img
from stellody.ui.include_box import (
    CREDITS_LABEL,
    EPS_LABEL,
    INCLUDE_HEADING,
    MIXES_LABEL,
    SERIES_LABEL,
    UNSTATED_LABEL,
)
from stellody.ui.results_filter import (
    ALBUMS_LABEL,
    ARTISTS_LABEL,
    SHOW_HEADING,
    SHOW_SERIES_LABEL,
)
from stellody.ui.results_foot import (
    CLOSE_LABEL,
    COPY_ICON,
    COPY_LABEL,
    FILTER_LABEL,
    SHOP_ICON,
    SHOPS_LABEL,
)
from stellody.ui.results_pager import NEXT_ICON as NEXT_PAGE_ICON
from stellody.ui.results_pager import PREVIOUS_ICON as PREVIOUS_PAGE_ICON
from stellody.ui.results_words import NEXT_PAGE, PREVIOUS_PAGE
from stellody.ui.shop_form import SAVE_ICON, SAVE_LABEL, TRY_ICON, TRY_LABEL
from stellody.ui.shop_rows import (
    ADD_ICON,
    ADD_LABEL,
    DELETE_ICON,
    DRAG_ICON,
    EDIT_ICON,
    PUT_BACK_ICON,
    PUT_BACK_LABEL,
)
from stellody.ui.taste_controls import TASTE_ICON, TASTE_LABEL
from stellody.ui.taste_prompt import UPDATE_LABEL
from stellody.ui.tray_metrics import DISCOVER_TOOLTIP, STOP_DISCOVERY_TOOLTIP
from stellody.ui.year_fields import FROM_LABEL, TO_LABEL


def _asking_html() -> str:
    """Starting a run, what it asks about and how to stop it."""
    return (
        "<h3>Finding music you do not own</h3>"
        "<p>"
        + img(resources.discover_icon_path())
        + f"Press the button whose tooltip reads <b>{DISCOVER_TOOLTIP}</b>, tick "
        f"the genres worth looking in, then press <b>{FIND_LABEL}</b>. The dialog "
        "closes: a run takes minutes and is watched from the toolbar rather "
        "than from a dialog sat over everything.</p>"
        f"<p><b>{INCLUDE_HEADING}</b> Five boxes say what else a run takes "
        f"in. <b>{CREDITS_LABEL}</b> asks about the artists on the tracks of "
        "an album filed under Various Artists, which is otherwise left out. "
        f"<b>{SERIES_LABEL}</b> finds the volumes you lack of each series you "
        "hold, such as Global Underground: Adapt, listed under a heading "
        "marked as a series; a compilation filed under the DJ who mixed it, "
        "such as Fabric 97: Tale of Us, counts too. That shows on the middle "
        f"bar as <b>{STAGE_NAMES[DiscoveryStage.SERIES]}</b> once the artists "
        "are done; with the box left clear the middle bar stays empty. "
        f"<b>{MIXES_LABEL}</b> offers the mixes an artist made, such as "
        "Sasha's Involver; a greatest hits package is never offered. "
        f"<b>{EPS_LABEL}</b> offers EPs, which are otherwise left out whatever "
        "their length. The line "
        "beneath the boxes says how many artists and series have not been "
        "looked up before and roughly what that adds; the first time, it can "
        "be many minutes.</p>"
        f"<p><b>Years.</b> <b>{FROM_LABEL}</b> and <b>{TO_LABEL}</b> take a "
        "year each; either may be left empty. They decide what is offered, "
        "not who is asked about: a 1977 album you hold can still lead to a "
        "record from 2025. An album is judged by the year it first came out, "
        "so a recent reissue of an old record counts as old. One whose year "
        "the catalogue does not state is left out while years are set. The "
        "suggested artists are then checked too, which shows on the last "
        f"bar as <b>{STAGE_NAMES[DiscoveryStage.DATING]}</b> and can add "
        "minutes the first time.</p>"
        f"<p><b>{FEWEST_LABEL}.</b> Albums and EPs shorter than this are "
        f"not offered; it starts at {DEFAULT_FEWEST_TRACKS}, so EPs and "
        "singles dressed as albums stay out. Empty the field to see every "
        "length. An album's length is the one most of its editions share, "
        "unless a deluxe edition is longer. One whose length the catalogue "
        f"does not state is left out unless <b>{UNSTATED_LABEL}</b> is "
        "ticked; volumes of a series are never held to the minimum.</p>"
        "<p><b>While it runs.</b> Three bars sit beside the button, one for "
        "each stage of the run: the first asks what the artists you already "
        "hold have released and who resembles them, the middle one looks for "
        "the other volumes of your compilations, the last asks what each of "
        "those suggested artists plays. Hover the bars to see who is being "
        "asked about and how many are left; the right hand end of the bar "
        "says roughly how long remains, as does the line along the foot of "
        "the window. Nothing about you is sent: artist names, a few of your "
        "album titles where a name is shared or a compilation is looked up, "
        "and nothing else of your collection.</p>"
        "<p>Each genre's styles fold away behind the arrow beside it; press "
        "the arrow to show them. The dialog remembers which you left open; "
        "a folded genre says how many of its styles are ticked.</p>"
        "<p>"
        + img(resources.find_asset(SELECT_ALL_ICON))
        + f"The catalogue holds {len(GENRES)} boxes, so the control at the "
        "foot of that dialog ticks every one of them in a single press. It "
        "says which of the two things a press would do, offering to clear "
        "them all once "
        "everything is ticked.</p>"
        "<p>"
        + img(resources.find_asset(TASTE_ICON))
        + f"<b>{TASTE_LABEL}.</b> Pressing <b>{FIND_LABEL}</b> with a selection "
        "no profile holds offers to save it under a name: the genres ticked, "
        f"the {INCLUDE_HEADING.rstrip(':')} boxes, the years and the fewest "
        f"tracks. The same offer can instead <b>{UPDATE_LABEL}</b> a profile "
        "already saved, suggesting the one last chosen: choose a profile, set "
        f"years, press <b>{FIND_LABEL}</b> and it is updated under its own name. "
        "The button "
        f"beside <b>{SELECT_ALL_LABEL}</b> then lifts your profiles "
        "alphabetically; choosing one puts that whole selection back. Each "
        "profile has its own delete button at its left, which asks first; a "
        "list too long for the screen scrolls. With none saved the button is "
        f"disabled. Both genre filters offer the same profiles beside "
        f"<b>{CLEAR_LABEL}</b>, where a profile ticks its genres and puts its "
        "years back; filtering there by genres and years no profile holds "
        "offers to save them too. "
        "It is "
        "one list, so a profile deleted in any of these dialogs is gone from "
        "all of them.</p>"
        f"<p><b>Stopping.</b> While a run is going the button wears a cross "
        f"and its tooltip reads <b>{STOP_DISCOVERY_TOOLTIP}</b>. One press "
        "stops it there and then, with nothing to confirm; the request in "
        "flight is dropped rather than waited out. The last run's results are "
        "left exactly as they were. What the catalogues had already answered "
        "is kept rather than thrown away, so starting again asks only for "
        "what is still missing.</p>"
    )


def _answer_html() -> str:
    """Reading the answer, turning it and narrowing it."""
    return (
        "<p><b>What it found.</b> Every run that finishes opens its answer, "
        "including one that found nothing: an empty screen still says which "
        "genres were looked in, which a line along the top names. A "
        "<b>blue</b> name is an artist you hold, with albums by them you do "
        "not underneath. An <b>amber</b> name is an artist you hold nothing "
        "by; open one and its albums are fetched then, which takes a few "
        "seconds, so the strip at the top says who is being asked about. "
        "Every other line is an album title. Nothing in the list is ever a "
        "track.</p>"
        "<p>"
        + img(resources.unanswered_icon_path())
        + "<b>Where a name could not be answered for</b>, the button right of "
        "the discovery button lights up with the count of those artists in a red "
        "badge. Pressing it lists them under what went wrong: the catalogue "
        "refused; it knew nobody by that name; it knew several and none of "
        "your tags says which is yours. Until a run leaves somebody "
        "unanswered it is disabled, ringed in red like every button that "
        "cannot be pressed yet.</p>"
        "<p>"
        + img(resources.find_asset(PREVIOUS_PAGE_ICON))
        + img(resources.find_asset(NEXT_PAGE_ICON))
        + "<b>Turning the answer.</b> A whole library answers with hundreds "
        "of artists, so the answer is dealt across the width of the screen "
        f"and turned a page at a time. <b>{PREVIOUS_PAGE}</b> and "
        f"<b>{NEXT_PAGE}</b> sit under it with the page you are on between "
        "them; the direction that leads nowhere wears its picture struck "
        "through. Albums you tick stay ticked as you turn the pages, so a "
        "whole answer can go to a shop together.</p>"
        "<p>"
        + img(resources.filter_icon_path())
        + f"<b>Narrowing the answer.</b> <b>{FILTER_LABEL}</b>, at the right "
        "of the row beneath the answer, offers the genres that run looked in. "
        "Tick some to see only the artists you hold with an album of your own "
        "filed under one of them, plus the similar artists an earlier run "
        "found playing one; the button stays pressed in while it is on. Above "
        f"the genres, <b>{SHOW_HEADING}</b> {ALBUMS_LABEL}, {MIXES_LABEL}, "
        f"{SHOW_SERIES_LABEL} and {ARTISTS_LABEL} hide or show each kind of thing, "
        "with or without a genre ticked. Below the genres, the same year "
        "fields the search has show only albums first released in those "
        "years; similar artists have no year, so they stay. In the chooser, "
        f"<b>{FILTER_LABEL}</b> waits until something would be hidden; where "
        "a filter is already on, Clear then pressing it takes the filter off. "
        "A similar artist whose genre was never found is "
        "left out, with a line at the top saying how many. Ticks are kept "
        f"through it all, while Copy and <b>{SHOPS_LABEL}</b> act only on "
        "ticked albums you can see.</p>"
    )


def _spelled(number: int) -> str:
    """A number as the guide writes it: a word where there is one, else digits."""
    words = {value: word for word, value in NUMBER_WORDS.items()}
    return words.get(number, str(number))


def _shops_html() -> str:
    """Taking the ticked albums to a shop, then changing the shops."""
    return (
        "<p>"
        + img(resources.find_asset(SHOP_ICON))
        + img(resources.find_asset(COPY_ICON))
        + f"<b>Getting hold of it.</b> Tick any albums you want, then press "
        f"<b>{SHOPS_LABEL}</b> to choose a shop: your browser opens that "
        "shop's own search for each ticked album, one tab apiece; more than "
        f"{_spelled(MOST_WITHOUT_ASKING)} asks you first. The shops screen "
        "stays open so prices can "
        f"be compared across several. <b>{COPY_LABEL}</b> puts the ticked "
        "albums on the clipboard instead, one line each, for anywhere else "
        "you want to paste them.</p>"
        "<p>"
        + img(resources.find_asset(ADD_ICON))
        + img(resources.find_asset(EDIT_ICON))
        + img(resources.find_asset(DELETE_ICON))
        + img(resources.find_asset(DRAG_ICON))
        + img(resources.find_asset(TRY_ICON))
        + img(resources.find_asset(SAVE_ICON))
        + img(resources.find_asset(PUT_BACK_ICON))
        + f"<b>Changing the shops.</b> <b>{ADD_LABEL}</b> puts a shop of your "
        "own at the bottom of the list. The edit picture beside a shop opens it "
        "in a form; the delete picture removes it once you have said yes. Drag "
        "the grip beside a shop to move it, to any place from first to last, "
        "and the others make room as it goes; Ctrl+Up and Ctrl+Down do the "
        f"same. <b>{TRY_LABEL}</b> in the form opens its search for the first "
        "album you ticked, so you can see it works before "
        f"<b>{SAVE_LABEL}</b> keeps it. A line that cannot search is shown "
        f"greyed out with the reason, ready to mend. <b>{PUT_BACK_LABEL}</b> "
        f"restores the shops {APP_NAME} came with while keeping your own. A new "
        f"version of {APP_NAME} adds any shop it has gained, never one you "
        "deleted.</p>"
        "<p>"
        + img(resources.find_asset(CLOSE_ICON))
        + f"<b>{CLOSE_LABEL}</b> wears that picture on every dialog in the "
        "application. In Discover, the answer, the shops screen, the shop form "
        "and the two genre filters, the way out stands alone at the left, "
        "apart from what acts. In the "
        f"two genre filters <b>{CLEAR_LABEL}</b> wears that picture too, "
        f"unticking every box without leaving; <b>{CANCEL_LABEL}</b>, at the "
        "left, wears the filter picture struck through.</p>"
        f"<p>{NO_SHOP_AFFILIATION}</p>"
    )


def discovery_html() -> str:
    """The whole procedure, in the order somebody meets it."""
    return f"{_asking_html()}{_answer_html()}{_shops_html()}"
