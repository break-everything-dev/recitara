"""Runs the service: a port, a file that says where it is, a log, and an orderly end."""

import argparse
import faulthandler
import logging
import os
import secrets
import signal
import socket
import sys
import threading
from collections.abc import Sequence
from logging.handlers import RotatingFileHandler
from types import FrameType

import uvicorn
from fastapi import FastAPI

from recitara import __version__
from recitara.contract.address import Address, language
from recitara.contract.errors import explain
from recitara.files import write_atomically
from recitara.paths import address_file, logs_dir
from recitara.ports import RecitaraError
from recitara.project.jobs import JobRunner
from recitara.project.studio import Studio
from recitara.service.app import create_app
from recitara.service.life import IDLE_S, Life

log = logging.getLogger(__name__)

_PREDECESSOR_S = 15.0
"""How long a service that is just ending may take to tidy up."""


def main(arguments: Sequence[str] | None = None) -> int:
    """Serve until nobody needs it. Return the exit status."""
    parser = argparse.ArgumentParser(prog="recitara.service")
    parser.add_argument("--idle", type=float, default=IDLE_S, metavar="SECONDS")
    options = parser.parse_args(arguments)
    faulthandler.enable()  # So that a crash inside a speech library leaves a trace.
    try:
        serve(idle_s=options.idle)
    except Exception as error:
        message = explain(error)
        if message is None:
            raise
        print(message, file=sys.stderr)  # The client that started us shows it.
        return 1
    return 0


def serve(*, idle_s: float = IDLE_S) -> None:
    """Serve until somebody says stop, or until nobody has needed anything for ``idle_s``."""
    _log_to_file()
    studio = Studio()
    runner = JobRunner(on_quiet=studio.release_unused, wait_s=_PREDECESSOR_S)
    with _listen() as listener:
        address = Address(
            pid=os.getpid(),
            port=listener.getsockname()[1],
            token=secrets.token_urlsafe(32),
            version=__version__,
            language=language(),
        )

        def end() -> None:
            # First of all, so that nobody new comes to a door that is about to close. A
            # successor waits for the jobs lock, so the file is still ours.
            address_file().unlink(missing_ok=True)
            server.should_exit = True

        app = create_app(studio, runner, token=address.token, idle_s=idle_s, on_end=end)
        server = _Server(app)
        write_atomically(address_file(), address.model_dump_json().encode(), private=True)
        log.info("version %s, process %s, port %s", __version__, address.pid, address.port)
        # Not before we can be found: a locked store asks its owner, and that takes its time.
        threading.Thread(target=_move_keys, args=(studio,), name="keys", daemon=True).start()
        server.run(sockets=[listener])
        log.info("ended: %s", server.life.farewell)


def _move_keys(studio: Studio) -> None:
    """Take keys out of the file if the system has a better place for them by now."""
    try:
        moved = studio.config.move_keys()
    except RecitaraError as error:  # They stay where they are, and usable.
        log.warning("keys stay in the configuration file: %s", error)
    else:
        if moved:
            log.info("moved to %s: the keys for %s", studio.config.key_store, ", ".join(moved))


class _Server(uvicorn.Server):
    """A web server whose life the operating system can end, too."""

    def __init__(self, app: FastAPI) -> None:
        config = uvicorn.Config(app, log_config=None, access_log=False, timeout_graceful_shutdown=2)
        super().__init__(config)
        self.life: Life = app.state.life

    def handle_exit(self, sig: int, frame: FrameType | None) -> None:
        """Say goodbye on a signal; on a second one, do not wait for anybody."""
        self.force_exit = self.should_exit
        self.life.end(f"The background service was stopped ({signal.Signals(sig).name}).")


def _listen() -> socket.socket:
    # With TCP named, because asyncio only then sends every piece of an answer at once. Otherwise
    # the second one waits for the client to confirm the first, for 40 milliseconds each time.
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP)
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    return listener


def _log_to_file() -> None:
    folder = logs_dir()
    folder.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        folder / "recitara.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[handler],
    )
    for chatty in ("httpx", "faster_whisper"):
        logging.getLogger(chatty).setLevel(logging.WARNING)
