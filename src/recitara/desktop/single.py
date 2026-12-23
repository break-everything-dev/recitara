"""One window per data folder: a second start brings the first one to the front."""

import getpass
import hashlib
import json
import logging
import os
import time
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path

from filelock import FileLock, Timeout
from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

log = logging.getLogger(__name__)

_PATIENCE_MS = 1000
_START_S = 15.0
"""How long another window may take until it hears us. It may only just be starting."""
_ANSWER = b"coming\n"
ACTIVATION_VARIABLES = ("XDG_ACTIVATION_TOKEN", "DESKTOP_STARTUP_ID")
"""With these a desktop says that a user asked for this start, so that it may come forward."""


def _name(home: Path) -> str:
    """Name the meeting point of a data folder. Another user or folder has another one."""
    where = f"{getpass.getuser()} {home.absolute()}"
    return f"recitara-window-{hashlib.sha256(where.encode()).hexdigest()[:16]}"


def become_the_one(home: Path, book: str) -> FileLock | None:
    """Return the lock of the one window of a data folder, or ``None`` if there is one already.

    That one then comes forward and opens ``book``. It may only just be starting: two quick clicks
    in a menu start us twice before the first can hear anything. The system gives the lock back
    when a window ends, however it ends.
    """
    home.mkdir(parents=True, exist_ok=True)
    lock = FileLock(home / ".window.lock")
    deadline = time.monotonic() + _START_S
    while True:
        with suppress(Timeout):
            lock.acquire(timeout=0)
            return lock
        if knock(home, book):
            return None
        if time.monotonic() > deadline:
            log.warning("the window that is there does not answer, so here is another one")
            return lock
        time.sleep(0.05)


def knock(home: Path, book: str) -> bool:
    """Ask a window that is there already to come forward, and to open a book.

    Returns ``False`` if there is none.
    """
    line = QLocalSocket()
    line.connectToServer(_name(home))
    if not line.waitForConnected(_PATIENCE_MS):
        return False
    tokens = {name: os.environ[name] for name in ACTIVATION_VARIABLES if os.environ.get(name)}
    line.write(json.dumps({"book": book, "tokens": tokens}).encode() + b"\n")
    line.waitForBytesWritten(_PATIENCE_MS)
    # The other window answers, so that we do not leave before it has read everything.
    answered = _line_from(line) == _ANSWER
    line.disconnectFromServer()
    return answered


def _line_from(line: QLocalSocket) -> bytes:
    """Wait for a line. Both ends are on this computer and say what they have to say at once."""
    while not line.canReadLine():
        if not line.waitForReadyRead(_PATIENCE_MS):
            return b""
    return bytes(line.readLine().data())


def _message_in(said: bytes) -> tuple[str, dict[str, str]] | None:
    """Return the book and the activation tokens somebody sent, or ``None`` if it is not that."""
    try:
        message = json.loads(said)
        tokens = {str(name): str(token) for name, token in dict(message["tokens"]).items()}
        return str(message["book"]), tokens
    except (ValueError, KeyError, TypeError):
        log.warning("somebody knocked and said something we do not understand")
        return None


class Doorbell(QObject):
    """Hears when somebody starts the window a second time."""

    rung = Signal(str)
    """The id of a book to open, or an empty text."""

    def __init__(self, home: Path, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._open)
        name = _name(home)
        if not self._server.listen(name):
            # Nobody answered, so this is what a window left behind that crashed.
            QLocalServer.removeServer(name)
            if not self._server.listen(name):
                log.warning(
                    "a second window will not find this one: %s", self._server.errorString()
                )

    def _open(self) -> None:
        while line := self._server.nextPendingConnection():
            heard = _message_in(_line_from(line))
            if heard is not None:
                line.write(_ANSWER)
                line.waitForBytesWritten(_PATIENCE_MS)
            # Without an answer the other one knocks again, so words that came late are not lost.
            line.disconnectFromServer()
            line.deleteLater()
            if heard is not None:
                self._come(*heard)

    def _come(self, book: str, tokens: Mapping[str, str]) -> None:
        for name in ACTIVATION_VARIABLES:
            if name in tokens:
                os.environ[name] = tokens[name]  # Qt looks here when it comes forward.
        self.rung.emit(book)

    def close(self) -> None:
        """Take the bell down."""
        self._server.close()
