"""Notifications of the desktop, for when the window is not in front.

On Linux we speak to the notification service of the desktop ourselves: it is there without a
system tray, too, and gives us the token with which our window may come forward on Wayland. Qt's
own way through the tray icon serves everywhere else.
"""

import logging
import os
import queue
import sys
import threading
from collections.abc import Callable

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QSystemTrayIcon

from recitara.desktop.menu_entry import APP_ID

log = logging.getLogger(__name__)


class Notifications(QObject):
    """Tells something, and says when somebody has clicked on it."""

    clicked = Signal(str)
    """The id of the book a notification was about, or an empty text."""
    _undelivered = Signal(str, str, str)

    def __init__(self, tray: Callable[[], QSystemTrayIcon | None], parent: QObject) -> None:
        super().__init__(parent)
        self._tray = tray
        self._last_book = ""
        self._undelivered.connect(self._tell_through_tray)
        self._bus: _Bus | None = None
        if sys.platform == "linux":
            self._bus = _Bus(self.clicked.emit, self._undelivered.emit)

    def tell(self, title: str, text: str, book: str = "") -> None:
        """Show a notification. A click on it opens ``book``."""
        if self._bus and self._bus.works:
            self._bus.tell(title, text, book)
        else:
            self._tell_through_tray(title, text, book)

    def _tell_through_tray(self, title: str, text: str, book: str) -> None:
        tray = self._tray()
        if tray is None:
            log.info("nowhere to say: %s", title)
            return
        self._last_book = book
        tray.showMessage(title, text, tray.icon())

    def tray_message_clicked(self) -> None:
        """Pass on a click on a message of the tray icon; it does not say which one."""
        self.clicked.emit(self._last_book)

    def close(self) -> None:
        """Say nothing any more."""
        if self._bus:
            self._bus.close()


class _Bus:
    """The notification service of freedesktop.org, spoken to from a thread of its own."""

    def __init__(
        self, clicked: Callable[[str], None], undelivered: Callable[[str, str, str], None]
    ) -> None:
        self._clicked = clicked
        self._undelivered = undelivered
        self._wishes: queue.Queue[tuple[str, str, str] | None] = queue.Queue()
        self._thread: threading.Thread | None = None
        self.works = True
        """Until we know better."""

    def tell(self, title: str, text: str, book: str) -> None:
        if self._thread is None:
            # Not at the start of the program: most windows never have anything to say.
            self._thread = threading.Thread(target=self._run, name="notifications", daemon=True)
            self._thread.start()
        self._wishes.put((title, text, book))

    def close(self) -> None:
        self._wishes.put(None)

    def _run(self) -> None:
        try:
            from jeepney import MatchRule, message_bus
            from jeepney.io.threading import open_dbus_router

            with open_dbus_router("SESSION") as router:
                rule = MatchRule(
                    type="signal",
                    interface="org.freedesktop.Notifications",
                    path="/org/freedesktop/Notifications",
                )
                heard: queue.Queue[object] = queue.Queue()
                router.send_and_get_reply(message_bus.AddMatch(rule), timeout=5)
                with router.filter(rule, queue=heard):
                    self._serve(router, heard)
        except Exception as error:
            # No bus, no service on it, an answer we do not understand: all the same to us.
            log.info("the desktop shows no notifications: %s", error)
            self.works = False
            while not self._wishes.empty():
                if wish := self._wishes.get():
                    self._undelivered(*wish)

    def _serve(self, router: object, heard: "queue.Queue[object]") -> None:
        books: dict[int, str] = {}
        threading.Thread(target=self._hear, args=(heard, books), daemon=True).start()
        while (wish := self._wishes.get()) is not None:
            title, text, book = wish
            try:
                books[_notify(router, title, text)] = book
            except BaseException:
                self._wishes.put(wish)
                raise
        heard.put(None)

    def _hear(self, heard: "queue.Queue[object]", books: dict[int, str]) -> None:
        from jeepney import HeaderFields

        while (message := heard.get()) is not None:
            body = message.body  # type: ignore[attr-defined]
            member = message.header.fields.get(HeaderFields.member)  # type: ignore[attr-defined]
            if not body or body[0] not in books:
                continue
            if member == "ActivationToken":
                os.environ["XDG_ACTIVATION_TOKEN"] = body[1]
            elif member == "ActionInvoked":
                self._clicked(books[body[0]])
            elif member == "NotificationClosed":
                books.pop(body[0], None)


def _notify(router: object, title: str, text: str) -> int:
    from jeepney import DBusAddress, new_method_call

    service = DBusAddress(
        "/org/freedesktop/Notifications",
        bus_name="org.freedesktop.Notifications",
        interface="org.freedesktop.Notifications",
    )
    hints = {"desktop-entry": ("s", APP_ID)}
    # The text may contain simple markup on some desktops, and a title of a book may look so.
    plain = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    content = ("Recitara", 0, APP_ID, title, plain, ["default", "Open"], hints, -1)
    call = new_method_call(service, "Notify", "susssasa{sv}i", content)
    answer = router.send_and_get_reply(call, timeout=5)  # type: ignore[attr-defined]
    if answer.header.message_type.name == "error":
        raise RuntimeError(str(answer.body))
    return int(answer.body[0])
