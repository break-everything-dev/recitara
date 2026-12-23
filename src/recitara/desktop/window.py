"""The window as a thing on the screen: closing, hiding, coming back, being the only one."""

import logging
from collections.abc import Callable

from PySide6.QtCore import Q_ARG, QEvent, QMetaObject, QObject, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow
from PySide6.QtWidgets import QSystemTrayIcon

from recitara.contract.jobs import Job
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.jobs import now
from recitara.desktop.model.closing import Farewell, on_close, on_quit
from recitara.desktop.model.job_progress import announcement, headline
from recitara.desktop.notifications import Notifications
from recitara.desktop.preferences import OnClose, Place
from recitara.desktop.session import Session
from recitara.desktop.tray import Tray, lines_for, tray_available
from recitara.ports import RecitaraError

log = logging.getLogger(__name__)

_TRAY_CHECK_MS = 5000
_LINGER_MS = 10 * 60 * 1000
"""How long we stay after the work is done, for somebody to click on the notification."""
_LAST_CHANGES_MS = 3000
"""How long leaving may wait for changes to arrive. Usually they take a few hundredths."""


class WindowKeeper(QObject):
    """Decides when the window is on the screen, in the tray, or gone.

    ``title_of`` names a book by its id. ``ask`` is emitted when the user has to say what
    should become of the work; the window shows the question.
    """

    ask = Signal()
    open_book = Signal(str)
    leaving = Signal()

    def __init__(
        self,
        window: QQuickWindow,
        hub: Hub,
        session: Session | None,
        title_of: Callable[[str], str],
        *,
        has_tray: Callable[[], bool] = tray_available,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._window = window
        self._hub = hub
        self._session = session
        self._title_of = title_of
        self._has_tray = has_tray
        self._gone = False
        self._usual: QRect | None = None
        self.hidden = False
        """Whether the window has been sent to the background."""
        self.tray = Tray(self)
        self.notifications = Notifications(self._tray_icon, self)
        self.notifications.clicked.connect(self._notification_clicked)
        self.tray.icon.messageClicked.connect(self.notifications.tray_message_clicked)
        self.tray.show_window.connect(self.show)
        self.tray.open_book.connect(self._open)
        self.tray.stop.connect(self._stop)
        self.tray.quit.connect(self.quit)
        window.installEventFilter(self)
        # Nothing on the screen needs no graphics memory.
        window.setPersistentGraphics(False)
        window.setPersistentSceneGraph(False)
        hub.jobs.changed.connect(self.refresh)
        hub.jobs.tick.connect(self.refresh)
        hub.jobs.ended.connect(self._announce)
        hub.jobs.asked.connect(self._announce)
        hub.loudspeaker.changed.connect(self.refresh)
        hub.preferences.watch(self.refresh)
        hub.navigation.leaving.connect(self._finish_typing)
        # A tray can vanish with a restart of the panel, and nobody tells us.
        self._watch = QTimer(self, interval=_TRAY_CHECK_MS)
        self._watch.timeout.connect(self._do_not_get_lost)
        self._linger = QTimer(self, interval=_LINGER_MS, singleShot=True)
        self._linger.timeout.connect(self.leave)
        self.refresh()

    # ---- on the screen ----

    def restore_place(self) -> None:
        """Put the window where it was, if that place is still on a screen."""
        place = self._hub.preferences.value.place
        if place is None:
            return
        self._window.resize(place.width, place.height)
        wanted = QRect(place.x, place.y, place.width, place.height)
        # Enough of the title bar must show for the mouse to get hold of it.
        grip = QRect(wanted.x() + 40, wanted.y(), max(1, wanted.width() - 80), 40)
        if any(s.availableGeometry().intersects(grip) for s in QGuiApplication.screens()):
            self._window.setPosition(wanted.topLeft())
        if place.maximised:
            self._window.setWindowStates(Qt.WindowState.WindowMaximized)

    def show(self) -> None:
        """Bring the window to the front, from wherever it is."""
        self.hidden = False
        self._watch.stop()
        window = self._window
        states = window.windowStates() & ~Qt.WindowState.WindowMinimized
        if not window.isVisible():
            window.setVisible(True)
        window.setWindowStates(states)
        window.raise_()
        window.requestActivate()
        self.refresh()

    def _open(self, book: str) -> None:
        self.show()
        if book:
            self.open_book.emit(book)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802
        """Catch the close button, and remember where the window is."""
        kind = event.type()
        if kind == QEvent.Type.Close:
            # The answer is given here and not by Qt, which would only hide the window: also
            # one that was just minimised because there is no tray to find it in again.
            self.close()
            if not self._gone and self._window.isVisible():
                event.ignore()
                return True
        elif (
            kind in {QEvent.Type.Move, QEvent.Type.Resize}
            and self._window.windowStates() == Qt.WindowState.WindowNoState
        ):
            self._usual = self._window.geometry()
        return False

    # ---- closing ----

    @property
    def _working(self) -> bool:
        return bool(self._hub.jobs.active)

    def close(self) -> None:
        """Do what the user has chosen for the close button."""
        if self._session and self._session.ending:
            self.leave()
            return
        setting = self._hub.preferences.value.on_close
        self._part(on_close(setting, working=self._working, has_tray=self._has_tray()))

    def quit(self) -> None:
        """Quit, but ask first if work would be stopped."""
        self._part(on_quit(working=self._working))

    def _part(self, farewell: Farewell) -> None:
        match farewell:
            case Farewell.QUIT:
                self.leave()
            case Farewell.ASK:
                self.show()
                self.ask.emit()
            case Farewell.HIDE | Farewell.MINIMISE:
                self.go_to_background()

    def go_to_background(self) -> None:
        """Leave the screen and go on."""
        self._remember_place()
        self.hidden = True
        has_tray = self._has_tray()
        if has_tray:
            self.refresh()
            self._window.hide()
            self._watch.start()
        else:
            self._window.showMinimized()
        if not self._hub.preferences.value.explained_background:
            self._hub.preferences.change(explained_background=True)
            self._explain(has_tray=has_tray)

    def _explain(self, *, has_tray: bool) -> None:
        work = self._work()
        doing = f"{headline(*work[0])}. " if work else ""
        where = (
            "Click its icon in the system tray to open the window again, or to quit."
            if has_tray
            else "Its window is minimised."
        )
        self.notifications.tell("Recitara goes on in the background", f"{doing}{where}")

    def stop_and_quit(self) -> None:
        """Stop everything, then go. What is finished is kept."""
        jobs = self._hub.jobs.active
        waiting = {job.id for job in jobs}

        def stopped(job: str) -> None:
            waiting.discard(job)
            if not waiting:
                self.leave()

        for job in jobs:
            self._hub.link.ask(
                lambda client, job=job: client.cancel(job.id),  # type: ignore[misc]
                lambda _, id=job.id: stopped(id),  # type: ignore[misc]
                lambda _, id=job.id: stopped(id),  # type: ignore[misc]
            )
        # Whoever wants to leave is not kept waiting for a service that does not answer.
        QTimer.singleShot(3000, self.leave)

    def leave(self) -> None:
        """Go without questions, as soon as the last changes have arrived."""
        if self._gone:
            return
        self._finish_typing()
        self._gone = True
        self._remember_place()
        self.tray.show(False)
        self.notifications.close()
        self._hub.link.when_answered(self.leaving.emit, _LAST_CHANGES_MS)

    def _finish_typing(self) -> None:
        """Take what somebody is typing for said, as if they had gone on to the next field.

        A field tells its page when the keyboard leaves it. Shortcuts take the page away while the
        keyboard is still there, and the words would be gone without a trace.
        """
        item = self._window.activeFocusItem()
        while item is not None and item.metaObject().indexOfSignal("settled(QString)") < 0:
            item = item.parentItem()
        if item is not None:
            QMetaObject.invokeMethod(item, "settled", Q_ARG(str, item.property("text")))

    def let_go(self) -> None:
        """Stop watching the window, which is about to be taken apart."""
        self._gone = True
        self._watch.stop()
        self._window.removeEventFilter(self)

    def _remember_place(self) -> None:
        if not self._window.isVisible():
            return
        usual = self._usual or self._window.geometry()
        maximised = bool(self._window.windowStates() & Qt.WindowState.WindowMaximized)
        self._hub.preferences.change(
            place=Place(
                x=usual.x(),
                y=usual.y(),
                width=usual.width(),
                height=usual.height(),
                maximised=maximised,
            )
        )

    # ---- in the tray ----

    def _tray_icon(self) -> QSystemTrayIcon | None:
        return self.tray.icon if self._has_tray() else None

    def _work(self) -> list[tuple[Job, str]]:
        return [(job, self._title_of(job.subject)) for job in self._hub.jobs.active]

    def refresh(self) -> None:
        """Bring the icon and its menu up to date."""
        if self._gone:
            return
        self._leave_when_done()
        wanted = self.hidden or self._hub.preferences.value.always_in_tray
        shown = wanted and self._has_tray()
        if shown:
            work = self._work()
            self.tray.update(work, lines_for(work, now()))
        self.tray.show(shown)

    def _leave_when_done(self) -> None:
        """Go some time after the last work, if we are only here because of it."""
        only_for_work = self._hub.preferences.value.on_close is OnClose.KEEP_WHILE_WORKING
        busy = self._working or self._hub.loudspeaker.state == "playing"
        done = self.hidden and self.tray.icon.isVisible() and only_for_work and not busy
        if done != self._linger.isActive():
            if done:
                self._linger.start()
            else:
                self._linger.stop()

    def _do_not_get_lost(self) -> None:
        if self.hidden and not self._has_tray():
            log.info("the system tray is gone, so the window comes back minimised")
            self._window.showMinimized()
            self._watch.stop()

    def _stop(self, job: Job) -> None:
        def refused(error: RecitaraError) -> None:
            self.notifications.tell("It could not be stopped", str(error), job.subject)

        self._hub.jobs.cancel(job, refused)

    # ---- telling ----

    def _announce(self, job: Job) -> None:
        """Say that work has ended or needs an answer, if nobody is looking at the window."""
        cancelled = job.finished and not job.error and job.result is None
        if self._window.isActive() or cancelled or self._gone:
            return
        self.notifications.tell(*announcement(job, self._title_of(job.subject)), job.subject)

    def _notification_clicked(self, subject: str) -> None:
        self._open(subject)
