"""A real web server around a studio of fakes, in a thread of the test."""

import asyncio
import os
import sys
import threading
import time
import traceback
from collections import deque
from collections.abc import Mapping
from itertools import islice
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from recitara import __version__
from recitara.client import Client
from recitara.client.line import open_line
from recitara.contract.address import Address
from recitara.project.jobs import JobRunner
from recitara.project.studio import Studio
from recitara.service import news
from recitara.service.app import equip, make_routes
from recitara.service.life import IDLE_S, Life
from recitara.service.routes import service

TOKEN = "letmein"
PATIENCE_S = 60.0
"""How long to wait for what takes a moment. It costs nothing unless something is wrong, and a
computer with too much to do is not wrong."""

# Tests wait for the news. These look more often than anybody needs to.
service._LOOK_EVERY_S = 0.05
news._PROJECTS_EVERY_S = 0.1

_idle: list[FastAPI] = []
"""Applications nobody uses now. To make one takes longer than most tests."""


def take_app(studio: Studio, runner: JobRunner, life: Life | None = None) -> FastAPI:
    """Return an application that works with these; most likely the one of the test before."""
    app = _idle.pop() if _idle else make_routes(TOKEN)
    equip(app, studio, runner, life or Life(runner))
    return app


def give_back(app: FastAPI) -> None:
    """Leave an application that has shut down to the next test."""
    _idle.append(app)


class Diary:
    """Writes down what was asked, for a test that waits in vain."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app
        self._lines: deque[list] = deque(maxlen=12)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        line = [f"{scope['method']} {scope['path']}", time.monotonic(), None, ""]
        self._lines.append(line)

        async def noted(message: Message) -> None:
            if message["type"] == "http.response.start":
                line[3] = str(message["status"])
            await send(message)

        try:
            await self._app(scope, receive, noted)
        finally:
            line[2] = time.monotonic()

    def __str__(self) -> str:
        now = time.monotonic()
        return "\n".join(
            f"  {now - began:6.2f} s ago: {what}, {status or 'no answer yet'}, "
            + (f"done in {ended - began:.2f} s" if ended else "still open")
            for what, began, ended, status in self._lines
        )


class _Server(uvicorn.Server):
    """Ends when it is told to, and not a tenth of a second later."""

    async def main_loop(self) -> None:
        ticks = 0
        while not self.should_exit:
            ticks = (ticks + 1) % 1000
            await self.on_tick(ticks)
            await asyncio.sleep(0.01)


class Served:
    """The service without its process: it can be stopped, and says where it is."""

    def __init__(self, studio: Studio, runner: JobRunner, *, idle_s: float = IDLE_S) -> None:
        self.runner = runner
        self._server: uvicorn.Server
        self.life = Life(runner, idle_s=idle_s, on_end=self._end)
        self._app: FastAPI | None = take_app(studio, runner, self.life)
        self._diary = Diary(self._app)
        config = uvicorn.Config(self._diary, port=0, log_config=None, timeout_graceful_shutdown=1)
        self._server = _Server(config)
        self._thread = threading.Thread(target=self._server.run, name="service", daemon=True)
        self._thread.start()
        while not self._server.started:
            assert self._thread.is_alive()
            time.sleep(0.002)
        self.port = self._server.servers[0].sockets[0].getsockname()[1]
        self.client = Client(self.line())

    def line(self, keys: Mapping[str, str] | None = None) -> httpx.Client:
        address = Address(pid=os.getpid(), port=self.port, token=TOKEN, version=__version__)
        line = open_line(address, keys)
        line.timeout = httpx.Timeout(PATIENCE_S)
        return line

    def doing(self) -> str:
        """Say what was asked lately, which jobs there are, and where every thread is."""
        jobs = [f"  {job.kind} {job.subject}: {job.state}" for job in self.runner.all()]
        return "\n".join(
            ["Asked of the service:", str(self._diary), "Its jobs:", *jobs, whereabouts()]
        )

    def _end(self) -> None:
        self._server.should_exit = True

    def ended(self, within_s: float = PATIENCE_S) -> bool:
        self._thread.join(within_s)
        return not self._thread.is_alive()

    def stop(self) -> None:
        self.client.close()
        self.life.end("The test is over.")
        assert self.ended(), f"the service did not end\n{self.doing()}"
        if self._app:
            give_back(self._app)
        self._app = None


def whereabouts() -> str:
    """Say where every other thread is, the innermost call first."""
    names = {thread.ident: thread.name for thread in threading.enumerate()}
    said = ["The threads:"]
    for ident, frame in sys._current_frames().items():
        if ident != threading.get_ident():
            calls = [
                f"{Path(f.f_code.co_filename).name}:{line} {f.f_code.co_name}"
                for f, line in islice(traceback.walk_stack(frame), 6)
            ]
            said.append(f"  {names.get(ident, ident)}: " + " < ".join(calls))
    return "\n".join(said)
