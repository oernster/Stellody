"""FR-D100: an album's length, from the catalogue's editions to the memory.

Editions are handed to the client rather than fetched, in the shape the
release listing answered with on 2026-12-17: each carries its release group
whole and its media with their track counts.
"""

from __future__ import annotations

import json

import pytest

from stellody.application.remembering import ALBUMS
from stellody.domain.album_length import ANY_LENGTH
from stellody.domain.discovery import ReleaseGroup
from stellody.domain.including import Including
from stellody.infrastructure import catalogue_memory, paths
from stellody.infrastructure.catalogue import MusicBrainz
from stellody.infrastructure.file_shapes import album_as, album_from, including_from
from tests.infrastructure.test_discovery_sources import fetching

OK_COMPUTER = {"id": "okc", "title": "OK Computer", "primary-type": "Album"}
CREEP = {"id": "creep", "title": "Creep", "primary-type": "EP"}


def edition(group: dict, *counts: object, title: str = "", note: str = "") -> dict:
    """One edition of this group, one medium per count stated."""
    return {
        "title": title or group["title"],
        "disambiguation": note,
        "release-group": group,
        "media": [{"track-count": count} for count in counts],
    }


def albums(*editions: dict) -> tuple[ReleaseGroup, ...]:
    """What the client makes of these editions."""
    return MusicBrainz(fetching({"releases": list(editions)})).albums_of("id")


@pytest.fixture
def data_dir(monkeypatch: pytest.MonkeyPatch, tmp_path):
    """Keep every file this writes inside the test's own directory."""
    monkeypatch.setattr(paths, "data_dir", lambda: tmp_path)
    return tmp_path


class TestFoldingEditions:
    def test_editions_fold_into_one_album_each_in_first_met_order(self) -> None:
        found = albums(
            edition(CREEP, 4),
            edition(OK_COMPUTER, 12),
            edition(CREEP, 4),
            edition(OK_COMPUTER, 12),
        )
        assert [(group.title, group.tracks) for group in found] == [
            ("Creep", 4),
            ("OK Computer", 12),
        ]

    def test_the_length_is_the_one_most_editions_share(self) -> None:
        found = albums(edition(CREEP, 1), edition(CREEP, 4), edition(CREEP, 4))
        assert found[0].tracks == 4

    def test_every_disc_of_an_edition_counts(self) -> None:
        assert albums(edition(OK_COMPUTER, 12, 8))[0].tracks == 20

    def test_a_deluxe_edition_is_told_by_its_note(self) -> None:
        found = albums(
            edition(CREEP, 4),
            edition(CREEP, 4),
            edition(CREEP, 14, note="deluxe edition"),
        )
        assert found[0].tracks == 14

    def test_a_deluxe_edition_is_told_by_its_title(self) -> None:
        found = albums(edition(CREEP, 4), edition(CREEP, 11, title="Creep (Deluxe)"))
        assert found[0].tracks == 11

    @pytest.mark.parametrize("count", [None, 0, -3, "12", True])
    def test_a_count_that_is_no_count_states_no_length(self, count: object) -> None:
        assert albums(edition(OK_COMPUTER, count))[0].tracks is None

    def test_an_edition_with_no_media_states_no_length(self) -> None:
        bare = {"release-group": OK_COMPUTER}
        assert albums(bare)[0].tracks is None

    def test_an_edition_with_no_release_group_is_passed_over(self) -> None:
        assert albums({"title": "Loose", "media": []}, edition(CREEP, 4))[0].title == (
            "Creep"
        )

    def test_groups_with_no_identifier_are_told_apart_by_title(self) -> None:
        one = {"title": "One", "primary-type": "Album"}
        two = {"title": "Two", "primary-type": "Album"}
        found = albums(edition(one, 3), edition(two, 11))
        assert [(group.title, group.tracks) for group in found] == [
            ("One", 3),
            ("Two", 11),
        ]


class TestKeepingTheLength:
    def test_a_length_goes_into_the_file_and_comes_back(self) -> None:
        group = ReleaseGroup(title="OK Computer", tracks=12)
        assert album_from(json.loads(json.dumps(album_as(group)))) == group

    def test_no_length_is_written_as_none_and_read_back_so(self) -> None:
        written = album_as(ReleaseGroup(title="Demos"))
        assert written["tracks"] is None
        assert album_from(written).tracks is None

    def test_a_run_without_a_minimum_had_none(self) -> None:
        """A file from before FR-D100 is read as no minimum with EPs kept,
        which is what such a run did."""
        assert including_from({"including": {"mixes": True}}) == Including(
            fewest_tracks=ANY_LENGTH, eps=True
        )
        assert including_from({}) == Including(fewest_tracks=ANY_LENGTH, eps=True)

    def test_the_choice_on_eps_comes_back(self) -> None:
        stated = {"including": {"eps": False, "fewest_tracks": 10}}
        assert not including_from(stated).eps


class TestTellingAnEp:
    """FR-D101: MusicBrainz types a release group Album or EP."""

    def test_an_ep_is_marked_and_an_album_is_not(self) -> None:
        found = albums(edition(CREEP, 4), edition(OK_COMPUTER, 12))
        assert [(group.title, group.ep) for group in found] == [
            ("Creep", True),
            ("OK Computer", False),
        ]

    def test_the_mark_goes_into_the_file_and_comes_back(self) -> None:
        group = ReleaseGroup(title="Creep", tracks=4, ep=True)
        assert album_from(json.loads(json.dumps(album_as(group)))) == group

    @pytest.mark.parametrize("stated", ["yes", 1, None])
    def test_a_mark_that_is_no_yes_is_no_ep(self, stated: object) -> None:
        written = {**album_as(ReleaseGroup(title="Creep")), "ep": stated}
        assert not album_from(written).ep

    def test_an_answer_kept_before_eps_were_told_is_asked_again(self, data_dir) -> None:
        catalogue_memory.memory_path().write_text(
            json.dumps(
                {ALBUMS: {"before": [{"title": "Old", "released": "", "tracks": 4}]}}
            ),
            encoding="utf-8",
        )
        assert "before" not in catalogue_memory.remembered().albums


class TestTheCatalogueMemory:
    def test_an_answer_kept_before_lengths_is_asked_for_again(self, data_dir) -> None:
        """Read, every album in it would be of unstated length."""
        catalogue_memory.memory_path().write_text(
            json.dumps(
                {
                    ALBUMS: {
                        "before": [{"title": "Old", "released": "1997"}],
                        "after": [
                            {
                                "title": "New",
                                "released": "1997",
                                "tracks": 12,
                                "ep": False,
                            }
                        ],
                    }
                }
            ),
            encoding="utf-8",
        )
        kept = catalogue_memory.remembered()
        assert "before" not in kept.albums
        assert kept.albums["after"][0].tracks == 12

    def test_a_noted_answer_before_lengths_is_asked_for_again(self, data_dir) -> None:
        catalogue_memory.journal_path().write_text(
            json.dumps(
                {
                    "kind": ALBUMS,
                    "key": "before",
                    "when": 1.0,
                    "answer": [{"title": "Old", "released": "1997"}],
                }
            )
            + "\n",
            encoding="utf-8",
        )
        assert "before" not in catalogue_memory.remembered().albums
