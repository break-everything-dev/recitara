"""Media keys, headphone buttons and the media panel of the desktop, on Linux.

They all speak MPRIS over D-Bus, so a book can be paused while the window is hidden. As with
notifications we speak it ourselves: Qt for Python cannot send the 64-bit numbers it needs.
https://specifications.freedesktop.org/mpris-spec/latest/
"""

import logging
import queue
import sys
import threading
import time
from dataclasses import dataclass, replace
from typing import Any

from PySide6.QtCore import QObject, QTimer, QUrl, Signal

from recitara.desktop.bridge.hub import Hub
from recitara.desktop.menu_entry import APP_ID

log = logging.getLogger(__name__)

_NAME = f"org.mpris.MediaPlayer2.{APP_ID}"
_PATH = "/org/mpris/MediaPlayer2"
_ROOT, _PLAYER = "org.mpris.MediaPlayer2", "org.mpris.MediaPlayer2.Player"
_PROPERTIES = "org.freedesktop.DBus.Properties"
_STATES = {"playing": "Playing", "paused": "Paused", "loading": "Playing"}
_JUMP_S = 1.5
"""A place this far from the one expected was gone to, and not reached by playing."""

_LEAVE_MS = 5000
"""Between two chapters there is a moment without a sound; the panel stays for longer than that."""

Values = dict[str, tuple[str, Any]]


@dataclass(frozen=True)
class Playing:
    """What the panel shows, frozen, so that another thread may read it."""

    state: str = "Stopped"
    title: str = ""
    album: str = ""
    author: str = ""
    picture: str = ""
    chapter: int = 0
    duration: float = 0.0
    rate: float = 1.0
    volume: float = 1.0
    before: bool = False
    after: bool = False
    position: float = 0.0
    at: float = 0.0
    """When it was at that position, by the monotonic clock."""

    def position_now(self) -> float:
        """Work out how far it has come meanwhile."""
        passed = time.monotonic() - self.at if self.state == "Playing" else 0.0
        return self.position + passed * self.rate

    def values(self) -> Values:
        """Return what MPRIS calls the properties of a player, except for the position."""
        about = {
            "mpris:trackid": ("o", f"/org/{APP_ID}/chapter/{self.chapter}"),
            "mpris:length": ("x", int(self.duration * 1e6)),
            "xesam:title": ("s", self.title),
            "xesam:album": ("s", self.album),
            "xesam:artist": ("as", [self.author] if self.author else []),
        }
        if self.picture:
            about["mpris:artUrl"] = ("s", self.picture)
        return {
            "PlaybackStatus": ("s", self.state),
            "Rate": ("d", self.rate),
            "MinimumRate": ("d", 0.5),
            "MaximumRate": ("d", 2.0),
            "Volume": ("d", self.volume),
            "Metadata": ("a{sv}", about),
            "CanGoNext": ("b", self.after),
            "CanGoPrevious": ("b", self.before),
            **dict.fromkeys(("CanPlay", "CanPause", "CanSeek", "CanControl"), ("b", True)),
        }


class MediaPanel(QObject):
    """Tells the desktop which chapter plays, and does what its buttons say."""

    raise_wanted = Signal()
    quit_wanted = Signal()
    _asked = Signal(str, float)

    def __init__(self, hub: Hub, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._hub = hub
        self._now = Playing()
        self._pictures: dict[str, str] = {}
        self._bus: _Bus | None = None
        self._asked.connect(self._do)
        self._leaving = QTimer(self, singleShot=True, interval=_LEAVE_MS)
        self._leaving.timeout.connect(self.close)
        if sys.platform.startswith("linux"):
            hub.audiobook.changed.connect(self._look)
            hub.loudspeaker.moved.connect(self._look)

    def _look(self) -> None:
        """Bring the panel up to date. It appears with the first chapter that plays."""
        book, speaker = self._hub.audiobook, self._hub.loudspeaker
        recording = book.recording if book.on else None
        if recording is None:
            self._show(Playing())
            return
        self._fetch_picture(recording.book)
        self._show(
            Playing(
                state=_STATES.get(speaker.state, "Stopped"),
                title=speaker.title,
                album=recording.title,
                author=recording.author,
                picture=self._pictures.get(recording.book, ""),
                chapter=book.index,
                duration=speaker.duration,
                rate=speaker.rate,
                volume=speaker.volume,
                before=True,  # Back to its beginning, at least.
                after=book.beside(1) is not None,
                position=speaker.position,
                at=time.monotonic(),
            )
        )

    def _fetch_picture(self, book: str) -> None:
        if book in self._pictures:
            return
        self._pictures[book] = ""

        def show(path: str) -> None:
            self._pictures[book] = QUrl.fromLocalFile(path).toString()

        self._hub.link.ask(lambda client: client.cover(book).path, show, lambda _: None)

    def _show(self, now: Playing) -> None:
        before, self._now = self._now, now
        if now.state != "Stopped":
            self._leaving.stop()
            self._bus = self._bus or _Bus(self._asked.emit)
        elif self._bus is None:
            return
        elif not self._leaving.isActive():
            self._leaving.start()
        self._bus.now = now
        same = replace(before, position=now.position, at=now.at) == now
        jumped = abs(now.position - before.position_now()) > _JUMP_S
        if not same or jumped:
            self._bus.tell(before, now, jumped=jumped)

    def _do(self, name: str, value: float) -> None:
        """Do what somebody has asked for, in the thread of the window."""
        book, speaker = self._hub.audiobook, self._hub.loudspeaker
        if name == "Raise":
            self.raise_wanted.emit()
        elif name == "Quit":
            self.quit_wanted.emit()
        elif not book.on:
            return
        elif name in {"Next", "Previous"}:
            book.go(1 if name == "Next" else -1)
        elif name == "Stop":
            speaker.stop()
        elif name == "Seek":
            speaker.skip(value)
        elif name == "SetPosition":
            speaker.seek(value)
        elif name == "Rate":
            speaker.setRate(max(0.5, min(2.0, value)))
        elif name == "Volume":
            speaker.setVolume(value)
        elif name == "PlayPause" or (name == "Play") == (speaker.state == "paused"):
            speaker.playOrPause()

    def close(self) -> None:
        """Leave the panel."""
        self._leaving.stop()
        if self._bus:
            self._bus.close()
            self._bus = None


class _Bus:
    """The D-Bus side: one thread answers, another tells what has changed."""

    def __init__(self, asked: Any) -> None:
        self._asked = asked
        self.now = Playing()
        self._news: queue.Queue[tuple[Playing, Playing, bool] | None] = queue.Queue()
        self._connection: Any = None
        threading.Thread(target=self._run, name="media panel", daemon=True).start()

    def tell(self, before: Playing, now: Playing, *, jumped: bool) -> None:
        self._news.put((before, now, jumped))

    def close(self) -> None:
        self._news.put(None)

    def _run(self) -> None:
        try:
            from jeepney import message_bus
            from jeepney.io.threading import open_dbus_connection

            self._connection = open_dbus_connection("SESSION")
            self._connection.send(message_bus.RequestName(_NAME))
            threading.Thread(target=self._answer, name="media keys", daemon=True).start()
            while (news := self._news.get()) is not None:
                self._signal(*news)
            self._connection.close()
        except Exception as error:
            # No bus, or one that hung up: there are no media keys then, and nothing else is lost.
            log.info("the desktop has no media panel: %s", error)

    def _signal(self, before: Playing, now: Playing, jumped: bool) -> None:
        from jeepney import DBusAddress, new_signal

        old, new = before.values(), now.values()
        changed = {name: value for name, value in new.items() if old[name] != value}
        if changed:
            where = DBusAddress(_PATH, interface=_PROPERTIES)
            content: tuple[object, ...] = (_PLAYER, changed, [])
            self._connection.send(new_signal(where, "PropertiesChanged", "sa{sv}as", content))
        if jumped:
            where = DBusAddress(_PATH, interface=_PLAYER)
            self._connection.send(new_signal(where, "Seeked", "x", (int(now.position * 1e6),)))

    def _answer(self) -> None:
        from jeepney import MessageType, new_error, new_method_return

        while True:
            try:
                message = self._connection.receive()
            except Exception:  # The connection is closed, by us or by the bus.
                return
            if message.header.message_type is not MessageType.method_call:
                continue
            try:
                signature, body = self._reply(message)
                answer = new_method_return(message, signature, body)
            except (KeyError, TypeError, ValueError, IndexError):
                answer = new_error(message, "org.freedesktop.DBus.Error.UnknownMethod")
            self._connection.send(answer)

    def _reply(self, message: Any) -> tuple[str | None, tuple[Any, ...]]:
        from jeepney import HeaderFields

        fields, body = message.header.fields, message.body
        interface, member = fields.get(HeaderFields.interface), fields[HeaderFields.member]
        if interface == _PROPERTIES:
            return self._property(member, body)
        if interface == _ROOT and member in {"Raise", "Quit"}:
            self._asked(member, 0.0)
        elif interface == _PLAYER and member == "Seek":
            self._asked(member, body[0] / 1e6)
        elif interface == _PLAYER and member == "SetPosition":
            # Somebody may still see the chapter before.
            if body[0] == self.now.values()["Metadata"][1]["mpris:trackid"][1]:
                self._asked(member, body[1] / 1e6)
        elif interface == _PLAYER and member in _COMMANDS:
            self._asked(member, 0.0)
        else:
            raise KeyError(member)
        return None, ()

    def _property(self, member: str, body: Any) -> tuple[str | None, tuple[Any, ...]]:
        values = _ABOUT_US if body[0] == _ROOT else self.now.values()
        if body[0] == _PLAYER:
            values["Position"] = ("x", int(self.now.position_now() * 1e6))
        if member == "GetAll":
            return "a{sv}", (values,)
        if member == "Get":
            return "v", (values[body[1]],)
        if member == "Set" and body[1] in {"Rate", "Volume"}:
            self._asked(body[1], float(body[2][1]))
            return None, ()
        raise KeyError(member)


_COMMANDS = {"Next", "Previous", "Pause", "PlayPause", "Stop", "Play"}
_ABOUT_US: Values = {
    "Identity": ("s", "Recitara"),
    "DesktopEntry": ("s", APP_ID),
    "CanRaise": ("b", True),
    "CanQuit": ("b", True),
    "HasTrackList": ("b", False),
    "SupportedUriSchemes": ("as", []),
    "SupportedMimeTypes": ("as", []),
}
