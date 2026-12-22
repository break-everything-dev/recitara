"""``recitara serve``: the web app."""

import logging
import os
import secrets
import socket
import threading
import time
import webbrowser
from logging.handlers import RotatingFileHandler
from typing import TYPE_CHECKING, Annotated

import typer

from recitara.cli.session import Session, session
from recitara.paths import home_dir
from recitara.ports import RecitaraError

if TYPE_CHECKING:
    from uvicorn import Server

DEFAULT_PORT = 8765
_LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}

HostOption = Annotated[
    str, typer.Option(help="Address to listen on. Beyond this computer a token is required.")
]
PortOption = Annotated[
    int | None, typer.Option(help=f"Default: {DEFAULT_PORT}, or the next free one.")
]
OpenOption = Annotated[bool, typer.Option("--open/--no-open", help="Open the browser.")]


def serve(
    ctx: typer.Context,
    port: PortOption = None,
    host: HostOption = "127.0.0.1",
    open_browser: OpenOption = True,
) -> None:
    """Start the web app and open it in the browser."""
    run_server(session(ctx), port=port, host=host, open_browser=open_browser)


def run_server(
    run: Session, *, port: int | None = None, host: str = "127.0.0.1", open_browser: bool = True
) -> None:
    """Serve until interrupted."""
    import uvicorn  # Slow to import, and no other command needs it.

    from recitara.server.app import create_app

    listener = _listen(host, port)
    token = None if host in _LOCAL_HOSTS else secrets.token_urlsafe(24)
    _log_to_file(debug=run.debug)
    address = _address(host, listener.getsockname()[1], token)
    config = uvicorn.Config(
        create_app(run.studio, token=token),
        log_config=None,
        access_log=False,  # Addresses may hold the token.
        timeout_graceful_shutdown=2,  # Progress streams would otherwise keep it alive.
    )
    server = uvicorn.Server(config)
    if open_browser:
        threading.Thread(target=_open_when_ready, args=(server, address), daemon=True).start()
    run.out.print(f"Recitara is running at {address}", soft_wrap=True)
    if token:
        run.out.print("Anybody with this address, token included, can use it.")
    run.out.print("Press Ctrl+C to stop.")
    try:
        server.run(sockets=[listener])
    except KeyboardInterrupt:
        run.out.print("Stopped.")


def _listen(host: str, port: int | None) -> socket.socket:
    """Open the port here, so that a taken one is a clear message or the next one."""
    candidates = [port] if port is not None else [*range(DEFAULT_PORT, DEFAULT_PORT + 20), 0]
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    for candidate in candidates:
        listener = socket.socket(family, socket.SOCK_STREAM)
        try:
            if os.name == "posix":  # On Windows this would let two programs share the port.
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind((host, candidate))
        except OSError as error:
            listener.close()
            if port is not None:
                raise RecitaraError(
                    f"Cannot listen on {host}, port {port}: {error.strerror}. Try another --port."
                ) from error
            continue
        return listener
    raise RecitaraError(f"Cannot listen on {host}. Is that an address of this computer?")


def _address(host: str, port: int, token: str | None) -> str:
    shown = {"0.0.0.0": socket.gethostname(), "::": socket.gethostname()}.get(host, host)
    if ":" in shown:
        shown = f"[{shown}]"
    return f"http://{shown}:{port}/" + (f"?token={token}" if token else "")


def _open_when_ready(server: "Server", address: str) -> None:
    while not server.started:
        time.sleep(0.05)
    webbrowser.open(address)


def _log_to_file(*, debug: bool) -> None:
    folder = home_dir() / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    handlers: list[logging.Handler] = [
        RotatingFileHandler(
            folder / "recitara.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
    ]
    if debug:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
