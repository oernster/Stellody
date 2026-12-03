"""Which of a station homepage's pictures to try as its logo (RADIO.md FR-R81)."""

from __future__ import annotations

from stellody.domain.station_icons import WELL_KNOWN, icon_addresses

SHARED = "https://jazz.example/share.jpg"


def test_the_worked_example_ranks_icons_before_the_shared_picture() -> None:
    page = (
        '<link rel="icon" href="/small.png" sizes="32x32">'
        '<meta property="og:image" content="' + SHARED + '">'
        '<link rel="icon" href="/large.png" sizes="192x192">'
        '<link rel="apple-touch-icon" href="/touch.png">'
    )
    assert icon_addresses(page) == (
        "/touch.png",
        "/large.png",
        "/small.png",
        *WELL_KNOWN,
        SHARED,
    )


def test_touch_icons_go_largest_first() -> None:
    page = (
        '<link rel="apple-touch-icon" href="/t120.png" sizes="120x120">'
        '<link rel="apple-touch-icon-precomposed" href="/t180.png" sizes="180x180">'
    )
    assert icon_addresses(page)[:2] == ("/t180.png", "/t120.png")


def test_a_page_with_nothing_declared_falls_back_to_custom() -> None:
    assert icon_addresses("<html><body>No icons</body></html>") == WELL_KNOWN


def test_a_shortcut_icon_counts_and_a_mask_icon_does_not() -> None:
    page = (
        '<link rel="shortcut icon" href="/s.ico">'
        '<link rel="mask-icon" href="/m.svg">'
        '<link rel="stylesheet" href="/site.css">'
    )
    assert icon_addresses(page) == ("/s.ico", *WELL_KNOWN)


def test_an_icon_or_picture_with_no_address_is_passed_over() -> None:
    page = '<link rel="icon"><meta property="og:image"><meta name="description">'
    assert icon_addresses(page) == WELL_KNOWN


def test_sizes_that_say_nothing_rank_as_unstated() -> None:
    page = (
        '<link rel="icon" href="/any.svg" sizes="any">'
        '<link rel="icon" href="/odd.png" sizes="bigxbig">'
        '<link rel="icon" href="/48.png" sizes="16x16 48x48">'
    )
    assert icon_addresses(page)[:3] == ("/48.png", "/any.svg", "/odd.png")


def test_an_address_named_twice_is_tried_once() -> None:
    page = (
        '<link rel="icon" href="/favicon.ico">'
        '<meta property="og:image" content="/favicon.ico">'
    )
    assert icon_addresses(page).count("/favicon.ico") == 1
