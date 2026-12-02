"""The way out to the Radio Browser directory (RADIO.md section 11).

One of the modules invariant 12 permits to open a connection. It asks the
directory's mirrors over HTTPS and reads the DNS service record naming them;
the directory in `application/radio_directory.py` decides which mirror, what to
ask and what to keep, so this module holds the machinery and no policy.

**It goes only to the directory.** Every address is checked against
`RADIO_DIRECTORY_REACH` before anything is opened, since a mirror's name
arrives from a DNS answer or a server list and so is foreign input; a redirect
is followed only within the same reach (`PinnedRedirects`, borrowed from the
update check rather than written twice).

**It says who is asking and nothing else.** The one user agent
(`courtesy.USER_AGENT`), an Accept header naming JSON, the question asked.

**Nothing about an answer is trusted.** No answer is read past
`ANSWER_CAP_BYTES`; a status of failure, a timeout, a refusal or a body that
is not JSON are all one `DirectoryRequestError`, which sends the directory to
the next mirror.
"""

from __future__ import annotations

import json
import random
import urllib.error
import urllib.parse
import urllib.request

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtNetwork import QDnsLookup

from stellody.application.radio_ports import DirectoryRequestError
from stellody.domain.radio import Parameters
from stellody.infrastructure.courtesy import USER_AGENT
from stellody.infrastructure.reach import RADIO_DIRECTORY_REACH, Reach
from stellody.infrastructure.update_source import Opener, admitted, pinned_opener

ACCEPT_HEADER = "application/json"
# How long one mirror is waited on before the next is asked. A search runs off
# the interface thread, so this bounds only how long a dead mirror costs.
REQUEST_TIMEOUT_S = 8.0
# The most of one answer that is read. The tag list is the largest the
# directory serves and runs to a few megabytes; anything past this is not an
# answer the directory gives, so it is refused rather than held.
MEBIBYTE = 1024 * 1024
ANSWER_CAP_MEBIBYTES = 32
ANSWER_CAP_BYTES = ANSWER_CAP_MEBIBYTES * MEBIBYTE
# How long the service record is waited on before the server list is asked.
LOOKUP_TIMEOUT_MS = 5000
# The characters left as they are in a path; the rest are escaped.
PATH_SAFE = "/"


class RadioBrowserTransport:
    """A DirectoryTransport over urllib, held to the directory's mirrors."""

    def __init__(
        self,
        opener: Opener | None = None,
        reach: Reach = RADIO_DIRECTORY_REACH,
        timeout_s: float = REQUEST_TIMEOUT_S,
        answer_cap_bytes: int = ANSWER_CAP_BYTES,
    ) -> None:
        self._reach = reach
        self._open = opener if opener is not None else pinned_opener(reach)
        self._timeout_s = timeout_s
        self._cap = answer_cap_bytes

    def address(self, host: str, path: str, parameters: Parameters = ()) -> str:
        """The address one question is asked at."""
        where = f"{self._reach.scheme}://{host}{urllib.parse.quote(path, PATH_SAFE)}"
        if not parameters:
            return where
        return f"{where}?{urllib.parse.urlencode(parameters)}"

    def get_json(self, host: str, path: str, parameters: Parameters = ()) -> object:
        """The decoded answer; DirectoryRequestError for any failure at all."""
        url = self.address(host, path, parameters)
        if not admitted(self._reach, url):
            raise DirectoryRequestError(f"not a directory address: {url}")
        request = urllib.request.Request(
            url, headers={"Accept": ACCEPT_HEADER, "User-Agent": USER_AGENT}
        )
        try:
            with self._open(request, timeout=self._timeout_s) as answer:
                body = answer.read(self._cap + 1)
        except (OSError, ValueError, urllib.error.URLError) as error:
            raise DirectoryRequestError(f"{host}: {error}") from error
        if len(body) > self._cap:
            raise DirectoryRequestError(f"{host}: answer larger than allowed")
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as error:
            raise DirectoryRequestError(f"{host}: answer is not JSON") from error


class QtMirrorRecords:
    """A MirrorRecords over Qt's DNS lookup; the standard library has no SRV.

    Asked off the interface thread, so it waits in a local event loop of its
    own, bounded by `LOOKUP_TIMEOUT_MS`. Every failure is an empty answer:
    the directory then reads the server list instead.
    """

    def __init__(self, timeout_ms: int = LOOKUP_TIMEOUT_MS) -> None:
        self._timeout_ms = timeout_ms

    def targets(self, service: str) -> tuple[str, ...]:
        """The record's targets, most preferred first; empty on any failure."""
        lookup = QDnsLookup(QDnsLookup.Type.SRV, service)
        waiting = QEventLoop()
        lookup.finished.connect(waiting.quit)
        QTimer.singleShot(self._timeout_ms, waiting.quit)
        lookup.lookup()
        if not lookup.isFinished():
            waiting.exec()
        if not lookup.isFinished():
            lookup.abort()
            return ()
        if lookup.error() != QDnsLookup.Error.NoError:
            return ()
        records = sorted(
            lookup.serviceRecords(), key=lambda r: (r.priority(), -r.weight())
        )
        return tuple(record.target() for record in records)


def shuffled(hosts: tuple[str, ...]) -> tuple[str, ...]:
    """The mirrors in a random order, so installations spread across them."""
    order = list(hosts)
    random.shuffle(order)
    return tuple(order)
