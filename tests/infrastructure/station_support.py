"""A loopback radio station, for testing the stream opener (RADIO.md 12).

A real HTTP server bound to 127.0.0.1 on a port the system picks, answering
each path as a test configures it: a stream with ICY metadata, a playlist
wrapper, HLS segments, a redirect. Nothing leaves the machine. It is one of the
test modules invariant 19 permits to hold networking machinery.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOOPBACK = "127.0.0.1"
ANY_PORT = 0
OK = 200
FOUND = 302
NOT_FOUND = 404
CLOSE_LIMIT_S = 5.0
ICY_UNIT_BYTES = 16


@dataclass
class Route:
    """How one path answers."""

    body: bytes = b""
    content_type: str = "audio/mpeg"
    status: int = OK
    headers: dict[str, str] = field(default_factory=dict)
    location: str = ""


def icy_block(title: str) -> bytes:
    """One ICY metadata block naming `title`, padded to whole units."""
    text = f"StreamTitle='{title}';".encode()
    units = -(-len(text) // ICY_UNIT_BYTES)
    return bytes([units]) + text.ljust(units * ICY_UNIT_BYTES, b"\0")


def with_icy(audio: bytes, interval: int, titles: list[str]) -> bytes:
    """Audio with a metadata block after every `interval` bytes.

    Each block names the next title in turn; the last title repeats, so a
    change partway is seen exactly once.
    """
    out = bytearray()
    for index, start in enumerate(range(0, len(audio), interval)):
        chunk = audio[start : start + interval]
        out += chunk
        if len(chunk) == interval:
            out += icy_block(titles[min(index, len(titles) - 1)])
    return bytes(out)


class Station:
    """A loopback server answering configured paths, recording every request."""

    def __init__(self, routes: dict[str, Route] | None = None) -> None:
        self.routes: dict[str, Route] = dict(routes or {})
        self.requests: list[tuple[str, dict[str, str]]] = []
        station = self

        class Handler(BaseHTTPRequestHandler):
            """One request, answered as its route says."""

            protocol_version = "HTTP/1.0"

            def do_GET(self) -> None:
                """Record the request, then answer it."""
                station.requests.append((self.path, dict(self.headers.items())))
                route = station.routes.get(self.path.split("?", 1)[0])
                if route is None:
                    self.send_response(NOT_FOUND)
                    self.end_headers()
                    return
                self.send_response(route.status)
                if route.location:
                    self.send_header("Location", route.location)
                self.send_header("Content-Type", route.content_type)
                # A real server states the length of a finite answer. FFmpeg's
                # own HTTP client reads an end with no length as an error,
                # which a segment fetched for HLS would otherwise end in.
                self.send_header("Content-Length", str(len(route.body)))
                for name, value in route.headers.items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(route.body)

            def log_message(self, format: str, *arguments: object) -> None:
                """Say nothing."""

            def log_error(self, format: str, *arguments: object) -> None:
                """Say nothing here either."""

        self._server = ThreadingHTTPServer((LOOPBACK, ANY_PORT), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def url(self, path: str) -> str:
        """The address of `path` on this station."""
        return f"http://{LOOPBACK}:{self._server.server_address[1]}{path}"

    def paths(self) -> list[str]:
        """Every path asked for, in order."""
        return [path for path, _headers in self.requests]

    def close(self) -> None:
        """Stop serving and let go of the socket."""
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(CLOSE_LIMIT_S)
