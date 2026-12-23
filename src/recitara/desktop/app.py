"""Puts the window together from its parts."""

import logging
from collections.abc import Callable

from PySide6.QtCore import QCoreApplication, QEvent, QObject
from PySide6.QtQml import QQmlEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtWidgets import QApplication

from recitara.desktop.bridge.appearance import Appearance
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.link import Connect, Link, connect
from recitara.desktop.bridge.navigation import Place
from recitara.desktop.bridge.window import WindowBridge
from recitara.desktop.collecting import Collector
from recitara.desktop.engine import UI_FOLDER, load, load_fonts, make_engine, prepare_rendering
from recitara.desktop.icons import app_icon
from recitara.desktop.media_panel import MediaPanel
from recitara.desktop.menu_entry import APP_ID
from recitara.desktop.portal import desktop_dialogs
from recitara.desktop.preferences import PreferenceStore
from recitara.desktop.session import Session
from recitara.desktop.tray import tray_available
from recitara.desktop.window import WindowKeeper

log = logging.getLogger(__name__)


def make_application(arguments: list[str]) -> QApplication:
    """Make the application object and tell the desktop who we are."""
    with desktop_dialogs():
        app = QApplication.instance() or QApplication(arguments)
    assert isinstance(app, QApplication), "the window needs an application with a system tray"
    app.setApplicationName("recitara")
    app.setApplicationDisplayName("Recitara")
    app.setOrganizationName("Recitara")
    app.setDesktopFileName(APP_ID)
    app.setWindowIcon(app_icon())
    # Closing the window is not quitting; WindowKeeper decides.
    app.setQuitOnLastWindowClosed(False)
    prepare_rendering()
    load_fonts()
    return app


class RecitaraWindow(QObject):
    """The window, everything behind it, and the order in which it all ends."""

    def __init__(
        self,
        app: QApplication,
        preferences: PreferenceStore,
        *,
        connector: Connect = connect,
        session: Session | None = None,
        has_tray: Callable[[], bool] = tray_available,
    ) -> None:
        super().__init__()
        self._collector = Collector(self)
        self.hub = Hub(Link(connector), preferences, Appearance(preferences))
        self.bridge = WindowBridge(self.hub, self)
        self.engine: QQmlEngine = make_engine()
        made = load(self.engine, UI_FOLDER / "shell" / "Main.qml", {"app": self.bridge})
        assert isinstance(made, QQuickWindow)
        self.window = made
        self.keeper = WindowKeeper(
            made, self.hub, session, self.bridge.title_of, has_tray=has_tray, parent=self
        )
        self.media_panel = MediaPanel(self.hub, self)
        self.media_panel.raise_wanted.connect(self.keeper.show)
        self.media_panel.quit_wanted.connect(self.keeper.quit)
        self._wanted = ""
        self.bridge.library_bridge.changed.connect(self._open_wanted)
        self.keeper.ask.connect(self.bridge.ask_quit)
        self.keeper.open_book.connect(self.open)
        self.keeper.leaving.connect(app.quit)
        self.bridge.close_wanted.connect(self.keeper.close)
        self.bridge.quit_wanted.connect(self.keeper.quit)
        self.bridge.background_wanted.connect(self.keeper.go_to_background)
        self.bridge.stop_and_quit_wanted.connect(self.keeper.stop_and_quit)

    def start(self, target: str = "") -> None:
        """Show the window at once, and look for the service meanwhile."""
        self.open(target)
        self.keeper.restore_place()
        self.window.show()
        self.hub.link.start()

    def open(self, target: str) -> None:
        """Open a page, ``page:new`` for instance, or a book by its id.

        A book opens where something happens or comes next, as soon as the shelf is known.
        """
        page = target.removeprefix("page:")
        if page != target:
            self.hub.navigation.go(Place(page))
        elif target:
            self._wanted = target
            self._open_wanted()

    def _open_wanted(self) -> None:
        library = self.bridge.library_bridge
        if not self._wanted or not library.ready:
            return
        book, self._wanted = self._wanted, ""
        section = library.section_of(book)
        if section:
            self.hub.navigation.go(Place("book", book, section))
        else:
            self.hub.notices.problem("This book is not in your library any more.")

    def come_forward(self, target: str) -> None:
        """Answer a second start of the program."""
        self.keeper.show()
        self.open(target)

    def close(self) -> None:
        """Take everything apart, QML first: it looks at the bridges to the very end."""
        self.hub.close()
        self.media_panel.close()
        self.keeper.let_go()
        for part in (self.window, self.engine):
            # By Qt and not by ``shiboken6.delete``: Qt for Python would not notice that the
            # window is gone, and free it a second time together with the engine.
            part.deleteLater()
            # Nothing runs any more that would come round to it.
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self._collector.close()
