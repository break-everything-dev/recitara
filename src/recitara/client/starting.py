"""Finds the background service of the data folder, or starts it."""

import hmac
import os
import secrets
import subprocess
import sys
import threading
import time
from collections.abc import Mapping
from pathlib import Path

import httpx
from pydantic import ValidationError

from recitara import __version__
from recitara.client.calls import ServiceGoneError
from recitara.client.client import Client
from recitara.contract.address import CHALLENGE_HEADER, PROOF_HEADER, Address, proof
from recitara.contract.errors import BusyError
from recitara.contract.keys import KEY_VARIABLES, KEYS_HEADER, keys_in, to_header
from recitara.paths import address_file, home_dir, logs_dir

_START_S = 90.0
"""How long a start may take. Usually three seconds, but a cold disk is slow."""
_STOP_S = 20.0
_ANSWER_S = 10.0
_LONGEST_WORK_S = 600.0
"""How long one answer may take. Reading a thick PDF or loading a model is not a job."""
_LOG_LIMIT = 1_000_000


def connect(*, start: bool = True) -> Client:
    """Return a client for the service of this data folder.

    The service is started if it is not running, unless ``start`` is false; then
    ``ServiceGoneError`` is raised. One of another version is replaced if it has nothing to
    do, and otherwise named in a ``BusyError``.
    """

    def renew(again: bool) -> httpx.Client:
        return _reach(start and again, replace=False)

    return Client(_reach(start, replace=True), renew=renew)


def _reach(start: bool, *, replace: bool) -> httpx.Client:
    address = _running()
    if address is not None and (not start or address.version == __version__):
        return _line(address)
    if not start:
        raise ServiceGoneError("The background service is not running.")
    if address is not None and not replace:
        raise BusyError("Recitara was updated in the meantime. Close it and open it again.")
    from filelock import FileLock, Timeout  # Slow to import, and rarely needed.

    home_dir().mkdir(parents=True, exist_ok=True)
    try:
        ours = FileLock(home_dir() / ".service.lock").acquire(timeout=_START_S + _STOP_S)
    except Timeout:
        raise ServiceGoneError(
            "Another Recitara is still trying to start the background service. Close it, and try "
            "again."
        ) from None
    with ours:
        address = _running()  # Somebody else may have started one while we waited.
        if address is not None and address.version != __version__:
            _end(address)
            address = None
        return _line(address or _start())


def _line(address: Address) -> httpx.Client:
    """Open a connection. The keys around us go along; see ``recitara.contract.keys``."""
    headers = {"Authorization": f"Bearer {address.token}"}
    if keys := keys_in(os.environ):
        headers[KEYS_HEADER] = to_header(keys)
    return httpx.Client(
        base_url=address.url,
        headers=headers,
        timeout=httpx.Timeout(_LONGEST_WORK_S, connect=_ANSWER_S),
        trust_env=False,  # A proxy has no business between us and ourselves.
    )


def _running() -> Address | None:
    """Return the address of the service if it answers.

    An old file is no proof, nor is an answer: it may come from another program that got the port
    of a service long gone. Until we know, it hears neither the token nor a key.
    """
    try:
        address = Address.model_validate_json(address_file().read_bytes())
    except (OSError, ValidationError):
        return None
    challenge = secrets.token_urlsafe()
    for _ in range(3):
        try:
            answer = httpx.get(
                f"{address.url}/api/health",
                headers={CHALLENGE_HEADER: challenge},
                timeout=_ANSWER_S,
                trust_env=False,
            )
        except httpx.TimeoutException:
            continue
        except httpx.TransportError:
            return None
        said = answer.headers.get(PROOF_HEADER, "")
        ours = hmac.compare_digest(said.encode(), proof(address.token, challenge).encode())
        return address if ours else None
    raise ServiceGoneError(
        f"The background service (process {address.pid}) is there but does not answer. "
        "If this goes on, end that process."
    )


def _end(address: Address) -> None:
    """Make room for our version, unless the other one is at work."""
    with _line(address) as line:
        answer = line.post("/api/quit", timeout=_ANSWER_S)
        if answer.status_code == httpx.codes.CONFLICT:
            raise BusyError(
                f"The background service is still version {address.version}, this is "
                f"{__version__}. {answer.json()['detail']} Wait until it has finished, or stop "
                "it with: recitara service stop --now"
            )
    deadline = time.monotonic() + _STOP_S
    while _running() is not None and time.monotonic() < deadline:
        time.sleep(0.1)


def _start() -> Address:
    output = logs_dir() / "service-output.log"
    process = _spawn(output)
    # Its end must be noticed by somebody, or it would remain as a zombie.
    threading.Thread(target=process.wait, daemon=True).start()
    deadline = time.monotonic() + _START_S
    while time.monotonic() < deadline:
        if (address := _running()) is not None:
            return address
        if process.returncode is not None:
            break
        time.sleep(0.05)
    raise ServiceGoneError(
        f"The background service did not start. {_last_line(output)} Details: {output}"
    )


def _spawn(output: Path) -> subprocess.Popen[bytes]:
    """Start the service as a process of its own that outlives us."""
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists() and output.stat().st_size > _LOG_LIMIT:
        output.unlink()
    windows = sys.platform == "win32"
    with output.open("ab") as log:
        return subprocess.Popen(
            # -P: a file called json.py in some folder must not become part of the service.
            [sys.executable, "-P", "-m", "recitara.service"],
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            cwd=home_dir(),  # Not where we happen to be: that folder could not be unmounted.
            env=_environment(os.environ),
            start_new_session=not windows,  # Ctrl+C in this terminal is not meant for it.
            creationflags=_WINDOWS_FLAGS if windows else 0,
        )


# With a console it cannot be seen. Without one, every helper program would open its own.
_WINDOWS_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(
    subprocess, "CREATE_NEW_PROCESS_GROUP", 0
)


def _environment(ours: Mapping[str, str]) -> dict[str, str]:
    """Return our environment without the keys: they are for our own requests only."""
    kept = {name: value for name, value in ours.items() if name not in KEY_VARIABLES}
    if "RECITARA_HOME" in kept:  # It may be relative to where we are.
        kept["RECITARA_HOME"] = str(home_dir().absolute())
    return kept


def _last_line(output: Path) -> str:
    try:
        lines = output.read_text(encoding="utf-8", errors="replace").split("\n")
    except OSError:
        return ""
    return next((line.strip() for line in reversed(lines) if line.strip()), "")
