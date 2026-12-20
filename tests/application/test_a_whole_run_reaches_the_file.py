"""A whole run, from a library to the file the results screen reads.

Owed since DISCOVERY.md first named it: the application tests assert the
report, the file tests write reports built by hand and the wiring tests use a
fake service, so nothing proved that what a run finds is what lands on disk.
Here the real service runs over a made-up library and hand-written sources,
then writes through the real writer into a temporary data directory; the file
is then read back as the results screen would read it.
"""

from __future__ import annotations

import json
import pathlib

import pytest
from discovery_support import Catalogue, Similarity, Waits, make_album, never, nothing

from stellody.application.discovering import Discovery
from stellody.application.values import RunOutcome
from stellody.domain.album_length import DEFAULT_FEWEST_TRACKS
from stellody.domain.discovery import ReleaseGroup, SimilarArtist
from stellody.infrastructure import discovery_file, paths

TICKED = ("Rock",)
U2_ID = "u2-id"
TALK_TALK = SimilarArtist(name="Talk Talk", identifier="tt-id")
COMIC = SimilarArtist(name="A Comedian", identifier="comic-id")
GABRIEL = SimilarArtist(name="Peter Gabriel", identifier="pg-id")
# One track over the minimum, so the album is offered on its length.
ACHTUNG_TRACKS = DEFAULT_FEWEST_TRACKS + 1
ACHTUNG = ReleaseGroup(
    title="Achtung Baby",
    genres=TICKED,
    released="1991-11-18",
    tracks=ACHTUNG_TRACKS,
)
# Held already, so a run must never offer it back.
JOSHUA = ReleaseGroup(title="The Joshua Tree", genres=TICKED, tracks=ACHTUNG_TRACKS)
# An EP, left out while the EPs box is unticked (FR-D101).
WIDE_AWAKE = ReleaseGroup(title="Wide Awake in America", genres=TICKED, ep=True)
UNKNOWN = "Nobody The Catalogue Knows"
JAZZ_ARTIST = "Miles Davis"


@pytest.fixture(autouse=True)
def data_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    """Keep the file this writes inside the test's own directory."""
    monkeypatch.setattr(paths, "data_dir", lambda: tmp_path)


def test_what_a_run_finds_is_what_the_file_holds() -> None:
    """Held albums, unticked genres and held artists never reach the file."""
    catalogue = Catalogue(
        identities={"U2": (U2_ID,), UNKNOWN: ()},
        albums={U2_ID: (JOSHUA, ACHTUNG, WIDE_AWAKE)},
        genres={TALK_TALK.identifier: TICKED, COMIC.identifier: ("Comedy",)},
    )
    service = Discovery(
        catalogue=catalogue,
        similarity=Similarity((TALK_TALK, COMIC, GABRIEL)),
        pause=Waits(),
    )
    library = (
        make_album("U2", JOSHUA.title, "Rock"),
        make_album(UNKNOWN, "A Record", "Rock"),
        make_album(GABRIEL.name, "So", "Pop"),
        make_album(JAZZ_ARTIST, "Kind of Blue", "Jazz"),
    )

    report = service.run(library, TICKED, nothing, never)
    where = discovery_file.write(report)

    assert report.outcome is RunOutcome.COMPLETED
    assert JAZZ_ARTIST not in catalogue.identified
    assert json.loads(where.read_text(encoding="utf-8")) == {
        "gaps": {
            "U2": {
                "albums": [
                    {
                        "title": ACHTUNG.title,
                        "kinds": [],
                        "genres": list(TICKED),
                        "released": ACHTUNG.released,
                        "tracks": ACHTUNG_TRACKS,
                        "ep": False,
                    }
                ],
                "artists": [
                    {"name": TALK_TALK.name, "identifier": TALK_TALK.identifier}
                ],
                "series": False,
            }
        },
        "unresolved": [UNKNOWN],
        "ambiguous": [],
        "failed": [],
        "ticked": list(TICKED),
        "years": {"earliest": None, "latest": None},
        # The defaults DISCOVERY.md section 3.4 states for a run that ticked
        # no Include box: own albums only, mixes offered, EPs and unstated
        # lengths left out, at the default minimum.
        "including": {
            "credits": False,
            "series": False,
            "mixes": True,
            "fewest_tracks": DEFAULT_FEWEST_TRACKS,
            "unstated": False,
            "eps": False,
        },
    }


def test_the_file_reads_back_as_the_run_that_wrote_it() -> None:
    """What the results screen is handed is what the run reported."""
    catalogue = Catalogue(
        identities={"U2": (U2_ID,)},
        albums={U2_ID: (JOSHUA, ACHTUNG)},
        genres={TALK_TALK.identifier: TICKED},
    )
    service = Discovery(
        catalogue=catalogue, similarity=Similarity((TALK_TALK,)), pause=Waits()
    )
    report = service.run(
        (make_album("U2", JOSHUA.title, "Rock"),), TICKED, nothing, never
    )
    discovery_file.write(report)

    last = discovery_file.read()

    assert last.gaps == report.gaps
    assert last.ticked == report.ticked
    assert last.including == report.including
