"""Whether the user is logging out, so that we never stand in the way."""

import os
import signal
import socket
import sys
from collections.abc import Callable
from contextlib import suppress

from PySide6.QtCore import QObject, QSocketNotifier
from PySide6.QtGui import QGuiApplication

_SIGNALS = ("SIGTERM", "SIGINT", "SIGHUP")


class Session(QObject):
    """Notices the end of the session, in the ways different desktops announce it."""

    def __init__(self, app: QGuiApplication, on_end: Callable[[], None]) -> None:
        super().__init__(app)
        self._ending = False
        self._on_end = on_end
        self._sockets: tuple[socket.socket, ...] = ()
        app.commitDataRequest.connect(self._announced)
        self._listen_to_signals()

    def _announced(self, _: object) -> None:
        self._ending = True

    @property
    def ending(self) -> bool:
        """Whether to go without asking anything."""
        return self._ending or _plasma_is_ending()

    def _listen_to_signals(self) -> None:
        """End in order when the system says so. A handler alone would wait for Qt to wake up."""
        if sys.platform == "win32":
            return
        ours, pythons = socket.socketpair()
        ours.setblocking(False)
        pythons.setblocking(False)
        self._sockets = ours, pythons
        signal.set_wakeup_fd(pythons.fileno(), warn_on_full_buffer=False)
        self._notifier = QSocketNotifier(ours.fileno(), QSocketNotifier.Type.Read, self)
        self._notifier.activated.connect(self._signalled)
        for name in _SIGNALS:
            signal.signal(getattr(signal, name), lambda *_: None)

    def _signalled(self) -> None:
        with suppress(OSError):
            self._sockets[0].recv(64)
        self._ending = True
        self._on_end()

    def close(self) -> None:
        """Leave the signals to others."""
        if sys.platform != "win32":
            signal.set_wakeup_fd(-1)
            for name in _SIGNALS:
                signal.signal(getattr(signal, name), signal.SIG_DFL)
        for end in self._sockets:
            end.close()


def _plasma_is_ending() -> bool:
    """Ask KDE Plasma. On Wayland it closes windows one by one and waits for each of them."""
    if "KDE" not in os.environ.get("XDG_CURRENT_DESKTOP", ""):
        return False
    from PySide6.QtDBus import QDBus, QDBusConnection, QDBusMessage

    question = QDBusMessage.createMethodCall(
        "org.kde.ksmserver", "/KSMServer", "org.kde.KSMServerInterface", "isShuttingDown"
    )
    question.setAutoStartService(False)
    answer = QDBusConnection.sessionBus().call(question, QDBus.CallMode.Block, 300)
    return answer.arguments() == [True]
