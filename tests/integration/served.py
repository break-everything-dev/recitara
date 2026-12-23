"""A real web server around a studio of fakes, in a thread of the test."""

import threading
import time

import httpx
import uvicorn

from recitara.client import Client
from recitara.project.jobs import JobRunner
from recitara.project.studio import Studio
from recitara.service.app import create_app

TOKEN = "letmein"


class Served:
    """The service without its process: it can be stopped, and says where it is."""

    def __init__(self, studio: Studio, runner: JobRunner, **options: float) -> None:
        self.runner = runner
        self._server: uvicorn.Server
        app = create_app(studio, runner, token=TOKEN, on_end=self._end, **options)
        self.life = app.state.life
        config = uvicorn.Config(app, port=0, log_config=None, timeout_graceful_shutdown=1)
        self._server = uvicorn.Server(config)
        self._thread = threading.Thread(target=self._server.run, daemon=True)
        self._thread.start()
        while not self._server.started:
            assert self._thread.is_alive()
            time.sleep(0.005)
        self.port = self._server.servers[0].sockets[0].getsockname()[1]
        self.client = Client(self.line())

    def line(self, **headers: str) -> httpx.Client:
        return httpx.Client(
            base_url=f"http://127.0.0.1:{self.port}",
            headers={"Authorization": f"Bearer {TOKEN}", **headers},
            trust_env=False,
        )

    def _end(self) -> None:
        self._server.should_exit = True

    def ended(self, within_s: float = 5) -> bool:
        self._thread.join(within_s)
        return not self._thread.is_alive()

    def stop(self) -> None:
        self.client.close()
        self.life.end("The test is over.")
        assert self.ended(15)
