"""Reading what the service sends for as long as somebody listens."""

import socket
from collections.abc import Iterable, Iterator
from contextlib import suppress

import httpx

from recitara.client.calls import Calls, Renew, gone, good

_SILENCE_S = 60.0
"""The service says something every five seconds, but a busy computer may be late."""


class StreamCalls(Calls):
    """Calls whose answers do not end by themselves."""

    def __init__(self, http: httpx.Client, *, renew: Renew | None = None) -> None:
        super().__init__(http, renew=renew)
        self._streams: set[httpx.Response] = set()

    def close(self) -> None:
        """Hang up. Whoever is reading a stream in another thread stops at once."""
        self._closed.set()
        for answer in tuple(self._streams):
            _hang_up(answer)
        self._line.close()

    def _stream(self, path: str) -> Iterator[tuple[str, bytes]]:
        """Yield the name and data of every event until the service ends the stream."""
        timeout = httpx.Timeout(10, read=_SILENCE_S)
        try:
            with self._line.used() as http, http.stream("GET", path, timeout=timeout) as answer:
                if not answer.is_success:
                    answer.read()
                    good(answer)
                self._streams.add(answer)
                try:
                    if not self._closed.is_set():  # ``close`` may have come too early to see us.
                        yield from events_in(answer.iter_bytes())
                finally:
                    self._streams.discard(answer)
        except httpx.TransportError as error:
            if not self._closed.is_set():
                raise gone(error) from error


def events_in(chunks: Iterable[bytes]) -> Iterator[tuple[str, bytes]]:
    """Take server-sent events apart.

    By hand, because ``iter_lines`` also breaks lines at characters that are ordinary text in
    a book, such as the Unicode line separator.
    """
    name, data, rest = "", b"", b""
    for chunk in chunks:
        *lines, rest = (rest + chunk).split(b"\n")
        for line in lines:
            if line.startswith(b"event: "):
                name = line.removeprefix(b"event: ").decode()
            elif line.startswith(b"data: "):
                data = line.removeprefix(b"data: ")
            elif not line and data:
                yield name, data
                name, data = "", b""


def _hang_up(answer: httpx.Response) -> None:
    """Shut the socket down under a thread that waits for it. Closing would not wake it."""
    stream = answer.extensions.get("network_stream")
    line = stream.get_extra_info("socket") if stream else None
    if isinstance(line, socket.socket):
        with suppress(OSError):  # It may be closed already.
            line.shutdown(socket.SHUT_RDWR)
