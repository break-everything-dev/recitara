"""Knows whether anybody needs the service, and ends it when nobody does."""

import asyncio
import time
from collections.abc import Callable

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from recitara.contract.keys import KEYS_HEADER, from_header
from recitara.project.jobs import JobRunner
from recitara.surroundings import lending

IDLE_S = 300.0


class Life:
    """Counts who is here.

    A client that listens to ``/api/events`` has a request open all the time, so open
    requests are all there is to count.
    """

    def __init__(
        self,
        runner: JobRunner,
        *,
        idle_s: float = IDLE_S,
        on_end: Callable[[], None] = lambda: None,
    ) -> None:
        self._runner = runner
        self._idle_s = idle_s
        self._on_end = on_end
        self._open = 0
        self._last_needed = time.monotonic()
        self.farewell = ""
        """Why the service is ending; empty while it is not."""

    def arrived(self) -> None:
        """Somebody asks for something."""
        self._open += 1

    def left(self) -> None:
        """Somebody got their answer, or hung up."""
        self._open -= 1
        self._last_needed = time.monotonic()

    def end(self, reason: str) -> None:
        """End the service. Open event streams say goodbye with ``reason``."""
        if not self.farewell:
            self.farewell = reason
            self._on_end()

    async def watch(self) -> None:
        """Look now and then, and end the service once it has been idle for long enough."""
        while not self.farewell:
            await asyncio.sleep(min(1.0, self._idle_s / 4))
            if self._open or self._runner.unfinished():
                self._last_needed = time.monotonic()
            elif time.monotonic() - self._last_needed > self._idle_s:
                self.end("Nobody needed the background service any more.")


class Reception:
    """Notes who comes and goes, and lends the service the keys they bring along."""

    def __init__(self, app: ASGIApp, *, life: Life) -> None:
        self._app = app
        self._life = life

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Pass a request on."""
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        keys = from_header(Headers(scope=scope).get(KEYS_HEADER, ""))
        self._life.arrived()
        try:
            with lending(keys):
                await self._app(scope, receive, send)
        finally:
            self._life.left()
