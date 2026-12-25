"""The window itself, as QML sees it: which page is open, and how things are with the service."""

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.desktop.bridge.frame import FrameBridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.library import LibraryBridge
from recitara.desktop.bridge.link import LinkState
from recitara.desktop.bridge.loudspeaker import Loudspeaker
from recitara.desktop.bridge.navigation import Navigation
from recitara.desktop.bridge.new_book import NewBookBridge
from recitara.desktop.bridge.notices import Notices
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.settings import SettingsBridge
from recitara.desktop.model.internet import name_of
from recitara.desktop.model.job_progress import headline

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_BANNERS = {
    LinkState.LOST: (
        "Recitara’s background service stopped. It is being started again, and this page "
        "carries on by itself."
    ),
    LinkState.ENDED: (
        "Recitara’s background service was ended. Nothing is being worked on until it is "
        "started again."
    ),
}


@QmlElement
@QmlUncreatable("There is one for the whole program.")
class WindowBridge(QObject):
    """The root of everything QML can reach."""

    changed = Signal()
    work_changed = Signal()
    ask_quit = Signal()
    """Asks whether to stop the work, to go on in the background, or to stay."""

    close_wanted = Signal()
    quit_wanted = Signal()
    background_wanted = Signal()
    stop_and_quit_wanted = Signal()

    def __init__(self, hub: Hub, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.hub = hub
        self.library_bridge = LibraryBridge(hub, self)
        self._new_book: NewBookBridge | None = None
        self._settings: SettingsBridge | None = None
        self._frame: FrameBridge | None = None
        hub.link.state_changed.connect(self.changed)
        hub.navigation.changed.connect(self._turn)
        hub.jobs.changed.connect(self.work_changed)

    def _turn(self) -> None:
        """Open or close a book when the place in the window changes."""
        book = self.hub.navigation.place.book
        before = self._frame
        if (before.book.id if before else "") == book:
            return
        self._frame = FrameBridge(self.hub, book, self) if book else None
        if self._frame:
            self._frame.changed.connect(self.changed)
        else:
            self.hub.appearance.bind(None)
        self.changed.emit()
        if before:  # Not before QML has let go of it.
            before.close()

    # ---- pages ----

    @Property(Navigation, constant=True)
    def navigation(self) -> QObject:
        """Where we are."""
        return self.hub.navigation

    @Property(Notices, constant=True)
    def notices(self) -> QObject:
        """The messages in the corner."""
        return self.hub.notices

    @Property(Loudspeaker, constant=True)
    def loudspeaker(self) -> QObject:
        """What can be heard."""
        return self.hub.loudspeaker

    @Property(LibraryBridge, constant=True)
    def library(self) -> QObject:
        """The shelf."""
        return self.library_bridge

    @Property(NewBookBridge, constant=True)
    def newBook(self) -> QObject:  # noqa: N802
        """The page where books come in."""
        self._new_book = self._new_book or NewBookBridge(self.hub, self)
        return self._new_book

    @Property(SettingsBridge, constant=True)
    def settings(self) -> QObject:
        """The settings."""
        self._settings = self._settings or SettingsBridge(self.hub, self.title_of, self)
        return self._settings

    @Property(FrameBridge, notify=changed)
    def book(self) -> QObject | None:
        """The open book, if there is one."""
        return self._frame

    @Property(str, notify=changed)
    def title(self) -> str:
        """What the title bar says."""
        title = self._frame.title if self._frame else ""
        return f"{title} – Recitara" if title else "Recitara"

    # ---- the service ----

    @Property(str, notify=changed)
    def link(self) -> str:
        """``connecting``, ``ready``, ``lost``, ``ended`` or ``failed``."""
        return self.hub.link.state.value

    @Property(str, notify=changed)
    def banner(self) -> str:
        """What to say above every page while the service is away."""
        return _BANNERS.get(self.hub.link.state, "")

    @Property(str, notify=changed)
    def linkProblem(self) -> str:  # noqa: N802
        """Why there is no service at all."""
        return self.hub.link.problem if self.hub.link.state is LinkState.FAILED else ""

    @Slot()
    def startService(self) -> None:  # noqa: N802
        """Try again to reach the service, or start it after somebody has ended it."""
        if self.hub.link.state is LinkState.FAILED:
            self.hub.link.start()
        else:
            # Asking for anything starts it.
            self.hub.link.ask(lambda client: client.health(), None, self.hub.notices.problem)

    # ---- closing ----

    @Slot()
    def close(self) -> None:
        """Close the window, whatever the user has set that to mean."""
        self.close_wanted.emit()

    @Slot()
    def quit(self) -> None:
        """Quit."""
        self.quit_wanted.emit()

    @Slot()
    def keepInBackground(self) -> None:  # noqa: N802
        """Go on without a window."""
        self.background_wanted.emit()

    @Slot()
    def stopAndQuit(self) -> None:  # noqa: N802
        """Stop the work, and quit."""
        self.stop_and_quit_wanted.emit()

    @Property("QStringList", notify=work_changed)
    def workInHand(self) -> list[str]:  # noqa: N802
        """What would be stopped by quitting, a line for each."""
        jobs = self.hub.jobs.active
        return [headline(job, self.title_of(job.subject)) for job in jobs]

    def title_of(self, subject: str) -> str:
        """Return the title of a book, or the name of an engine or a download."""
        return name_of(self.library_bridge.title_of(subject))
