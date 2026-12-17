"""The one place a discovery run opens a connection.

Two catalogues are asked things during a run and neither client holds a socket:
they hand a base address and some parameters to this, then get back what was
said. That is deliberate. The offline structural test names every module able
to open a connection; a discovery that reaches two services would otherwise
have added two more names to a list whose whole value is being short.

**It also means the courtesies cannot be forgotten in one client and honoured
in the other.** The gate, the user agent and the timeout are applied here, once.

**What comes back is an answer or a typed refusal, never a stack trace.** The
service above knows what to do with each: a refusal is waited out and asked
again, an unreachable host ends the run, anything else is recorded against that
artist and the run goes on.

**A request here can be given up on, which is the whole reason it is written
this way.** It used to block a thread inside `urlopen`, where nothing could
reach it: a listener who pressed stop waited out the request; against a
service that had gone quiet that was the full twenty second timeout. Nothing
portable interrupts a thread waiting on a socket, so the answer is not to wait
on one. Qt's network stack is event driven and a reply in flight can be
abandoned outright.

Measured on 2026-09-07 against a server that accepts a connection and then says
nothing: `abort()` ends the reply in under a millisecond, where the blocking
client sat there until its timeout. Qt was already a dependency and its network
module already in use, so this costs nothing that was not being paid.

**A connection idle long enough to have been closed is never offered again.**
The sockets are pooled between requests, which the gap the terms ask for makes
worth doing. A run then pauses thirty seconds between passes, which is longer
than the host's idle timeout, so the first ask of every pass was made down a
socket the host had already let go of. `resting.py` holds the measurement,
what it cost and the pause that lets such connections go before the host does.

**Every request is written down, which is an instrument rather than logging.**
Reported on 2026-09-08: `QIODevice::read (QNetworkReplyHttpImpl): device not
open`, written on the run's own thread; in three runs out of three, within 25
milliseconds of the run ending. Two explanations were tested and both were
disproved, which is the point at which an instrument is cheaper than another
guess. Qt's own messages already reach the diary carrying the thread that
wrote them; what was missing is which request each one sat beside. So each
request notes its address, what it came to and how long it took; the next
sighting can then be read against the line above it.
"""

from __future__ import annotations

import json
import time
import urllib.parse
from collections.abc import Callable

from PySide6.QtCore import QEventLoop, QTimer, QUrl
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from stellody.application.choosing_covers import Wanted, always_wanted
from stellody.application.discovery_ports import (
    RateRefused,
    SourceFailed,
    SourceTooSlow,
    SourceUnavailable,
)
from stellody.infrastructure import diary
from stellody.infrastructure.courtesy import (
    REFUSAL_CODES,
    SLEEP_SLICE_S,
    TIMEOUT_S,
    USER_AGENT,
    Gate,
)
from stellody.infrastructure.per_thread import PerThread
from stellody.infrastructure.reach import DISCOVERY_REACH, Reach
from stellody.infrastructure.resting import IDLE_LIMIT_S

# How often a request in flight asks whether anybody still wants it. The same
# slice the waits between requests are taken in, for the same reason and so
# there is one number rather than two that drift.
GIVE_UP_SLICE_MS = int(SLEEP_SLICE_S * 1000)
MS_PER_SECOND = 1000
# The statuses that mean the service is asking to be asked again rather than
# answering. Read off the reply's own header, since Qt reports a refusal as a
# protocol error rather than as an answer.
STATUS_ATTRIBUTE = QNetworkRequest.Attribute.HttpStatusCodeAttribute
# How much of what a service said about a refusal is worth keeping. Enough for
# a sentence, since the interesting part is whether it names a rate limit or
# says it is simply unavailable; a body can otherwise be a whole page.
SAID_LIMIT = 160
# Any language, stated so Qt does not state one. Measured on 2026-09-18: Qt
# adds `Accept-Language` by itself from the system locale wherever a request
# names none, so every ask said `en-GB` about the machine it came from while
# the privacy note said nothing did. Setting it here is what stops Qt adding
# its own: the test on the loopback service reads the header that arrives.
ACCEPT_LANGUAGE = "*"
# Every redirect is put to `_judged` first: Qt's own policy goes to any host.
REDIRECT_POLICY_ATTRIBUTE = QNetworkRequest.Attribute.RedirectPolicyAttribute
VERIFIED_REDIRECTS = QNetworkRequest.RedirectPolicy.UserVerifiedRedirectPolicy
# Where a reply abandoned for leaving the reach says where it was going.
REFUSED_PROPERTY = "stellodyRefusedRedirect"

# Handed one line about a request that has just ended. The diary is what fills
# this in; a test hands in a list instead.
Note = Callable[[str], None]


def _said(body: bytes) -> str:
    """What the service put in the body, in one line and cut short.

    A refusal usually carries its reason in the service's own words, which is
    the difference between being asked to slow down and being told the service
    is not there. Written down on 2026-09-08, when 21 refusals in one run left
    nothing to say which of the two it was.
    """
    try:
        answer = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        answer = None
    said = answer.get("error") if isinstance(answer, dict) else None
    spoken = str(said) if said else body.decode("utf-8", "replace")
    return " ".join(spoken.split())[:SAID_LIMIT]


class Fetcher:
    """Asks one service for JSON, at the rate its terms allow.

    One fetcher stands in front of one service, because it carries that
    service's gate and a gap owed to one says nothing about another. Each
    thread that asks does so through an access manager of its own; see
    `per_thread.py` for why and for when each is let go of.
    """

    def __init__(
        self,
        gate: Gate | None = None,
        timeout_s: float = TIMEOUT_S,
        manager: QNetworkAccessManager | None = None,
        note: Note = diary.note,
        idle_limit_s: float = IDLE_LIMIT_S,
        clock: Callable[[], float] = time.monotonic,
        reach: Reach = DISCOVERY_REACH,
    ) -> None:
        self._reach = reach
        self._gate = gate if gate is not None else Gate()
        self._timeout_s = timeout_s
        self._threads = PerThread(QNetworkAccessManager, clock, idle_limit_s, manager)
        self._note = note

    def _asking(self) -> QNetworkAccessManager:
        """An access manager belonging to the thread doing the asking."""
        return self._threads.here().pool

    def let_go_if_idle(self) -> None:
        """Close this thread's connections once they have stood past the limit.

        Asked from a run's pause (`resting.py`); see `PerThread` for the rest.
        """
        self._threads.let_go_if_idle()

    def json(
        self, address: str, parameters: dict[str, str], wanted: Wanted = always_wanted
    ) -> object:
        """What the service said, decoded; a typed error where it said nothing.

        The parameters are encoded here rather than by the caller, so a client
        needs no networking package of its own and the structural test that
        counts those packages keeps meaning what it says.

        `wanted` is asked throughout, during the gap owed to the service and
        again while the request is in flight. Answering False abandons the
        request there and then rather than at the end of it.
        """
        url = f"{address}?{urllib.parse.urlencode(parameters)}"
        if not self._gate.wait(wanted):
            raise SourceFailed(f"given up on before it was asked: {url}")
        started = time.monotonic()
        reply = self._sent(url)
        self._waited_on(reply, wanted)
        try:
            answer = self._read(reply, url, abandoned=not wanted())
        except (RateRefused, SourceFailed, SourceUnavailable) as ended:
            self._noted(url, started, f"{type(ended).__name__}: {ended}")
            raise
        self._noted(url, started, "answered")
        return answer

    def _noted(self, url: str, started: float, outcome: str) -> None:
        """Write down what one request came to and how long it took.

        The diary already carries Qt's own warnings with the thread that wrote
        them. This is the other half: a warning arriving between two of these
        lines can be read against the request it interrupted, which is what no
        amount of reasoning about the network stack could supply.
        """
        took = int((time.monotonic() - started) * MS_PER_SECOND)
        self._note(f"asked {url}: {outcome} in {took}ms")

    def _sent(self, url: str) -> QNetworkReply:
        """Put the question, without waiting for the answer.

        On a connection this fetcher can still believe in: one left standing
        longer than `IDLE_LIMIT_S` is thrown away first (`PerThread.ready`).
        """
        manager = self._threads.ready()
        request = QNetworkRequest(QUrl(url))
        request.setRawHeader(b"User-Agent", USER_AGENT.encode("utf-8"))
        request.setRawHeader(b"Accept-Language", ACCEPT_LANGUAGE.encode("utf-8"))
        request.setAttribute(REDIRECT_POLICY_ATTRIBUTE, VERIFIED_REDIRECTS)
        reply = manager.get(request)
        reply.redirected.connect(lambda target: self._judged(reply, target))
        return reply

    def _judged(self, reply: QNetworkReply, target: QUrl) -> None:
        """Let a redirect through only to a host this fetcher may reach.

        Measured on loopback: Qt followed a 302 to another host, re-sent the
        user agent with its contact address there, then believed the answer. One
        leaving the reach is abandoned and marked, so it reads as a service
        that could not be reached rather than as one that was slow.
        """
        onward = reply.url().resolved(target)
        if self._reach.admits(onward.scheme(), onward.host()):
            reply.redirectAllowed.emit()
            return
        reply.setProperty(REFUSED_PROPERTY, onward.toString())
        reply.abort()

    def _waited_on(self, reply: QNetworkReply, wanted: Wanted) -> None:
        """Wait for the reply, giving it up where nobody wants it any more.

        A loop of its own rather than the thread's: this runs on a worker with
        no loop running, so one is started for exactly as long as the request
        takes. Both timers are asked on THIS thread, so nothing here touches a
        Qt object across a thread boundary.
        """
        loop = QEventLoop()
        reply.finished.connect(loop.quit)
        giving_up = QTimer()
        giving_up.setInterval(GIVE_UP_SLICE_MS)
        giving_up.timeout.connect(lambda: None if wanted() else reply.abort())
        giving_up.start()
        QTimer.singleShot(int(self._timeout_s * MS_PER_SECOND), reply.abort)
        if not reply.isFinished():
            loop.exec()
        giving_up.stop()

    def _read(self, reply: QNetworkReply, url: str, abandoned: bool) -> object:
        """What the reply turned out to be: an answer, a refusal or a failure.

        The status is read off the reply rather than inferred from the error,
        since a service asking to be asked again arrives as a protocol error
        carrying a 429 or a 503, which is an ordinary answer to this run.

        A reply is abandoned for one of two reasons and Qt reports both the
        same way: somebody stopped wanting it; the wait ran out. Which it
        was is answered by asking whether it is still wanted, since only one
        of those two makes that False. They are different things to tell
        somebody, so they are different failures here.
        """
        try:
            status = reply.attribute(STATUS_ATTRIBUTE)
            trouble = reply.error()
            body = bytes(reply.readAll().data())
            refused = reply.property(REFUSED_PROPERTY)
        finally:
            reply.deleteLater()
        if refused:
            raise SourceUnavailable(f"redirect refused: {refused}")
        if status in REFUSAL_CODES:
            raise RateRefused(f"{status}, saying: {_said(body)}")
        if trouble is QNetworkReply.NetworkError.OperationCanceledError:
            if abandoned:
                raise SourceFailed(f"given up on part way through: {url}")
            raise SourceTooSlow(f"no answer inside {self._timeout_s:.0f} seconds")
        if status is not None and trouble is not QNetworkReply.NetworkError.NoError:
            raise SourceFailed(f"the service answered {status}")
        if trouble is not QNetworkReply.NetworkError.NoError:
            raise SourceUnavailable(f"nothing answered at all: {trouble.name}")
        try:
            return json.loads(body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as broken:
            raise SourceFailed(f"the answer could not be read: {broken}") from broken
