"""The icon in the system tray: what is being worked on, and a way back to the window."""

import sys
from functools import partial

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from recitara.contract.jobs import Job
from recitara.desktop.icons import tray_icon
from recitara.desktop.model.job_progress import tray_line

_STEPS = 50
"""The bar in the icon is at most 44 pixels wide; drawing it more often shows nothing new."""


def tray_available() -> bool:
    """Whether the desktop has a system tray right now."""
    return QSystemTrayIcon.isSystemTrayAvailable()


class Tray(QObject):
    """Shows itself when told to, and passes on what is chosen in its menu."""

    show_window = Signal()
    open_book = Signal(str)
    stop = Signal(object)
    quit = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.icon = QSystemTrayIcon(self)
        self._menu = QMenu()
        self._drawn: tuple[int | None, bool] | None = None
        self._work: list[tuple[Job, str]] = []
        self.icon.activated.connect(self._activated)
        self._build([])
        # On macOS the menu opens with the first click, and that is what people expect there.
        self.icon.setContextMenu(self._menu)

    def _activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        reasons = QSystemTrayIcon.ActivationReason
        wanted = {reasons.Trigger, reasons.DoubleClick, reasons.MiddleClick}
        if reason in wanted and sys.platform != "darwin":
            self.show_window.emit()

    def update(self, work: list[tuple[Job, str]], lines: list[str]) -> None:
        """Show what is being worked on: jobs with their titles, and what to say about them."""
        first = work[0][0] if work else None
        share = None if first is None else int(first.share * _STEPS)
        waits = first is not None and first.question is not None
        if self._drawn != (share, waits):
            self._drawn = (share, waits)
            self.icon.setIcon(tray_icon(None if share is None else share / _STEPS, waits=waits))
        self.icon.setToolTip("\n".join(lines) or "Recitara")
        if [j.id for j, _ in work] != [j.id for j, _ in self._work]:
            self._build(work)
        self._work = work
        for action, line in zip(self._lines, lines, strict=True):
            action.setText(line.replace("&", "&&"))

    def _build(self, work: list[tuple[Job, str]]) -> None:
        """Put the menu together. Only when jobs come or go: it may be open."""
        menu = self._menu
        menu.clear()
        show = menu.addAction("Show Recitara")
        show.triggered.connect(self.show_window)
        menu.setDefaultAction(show)
        self._lines: list[QAction] = []
        for job, title in work:
            menu.addSeparator()
            line = menu.addAction(title)
            line.triggered.connect(partial(self.open_book.emit, job.subject))
            self._lines.append(line)
            menu.addAction("Stop it").triggered.connect(partial(self.stop.emit, job))
        menu.addSeparator()
        menu.addAction("Quit Recitara").triggered.connect(self.quit)

    def show(self, shown: bool) -> None:
        """Appear or disappear."""
        if shown != self.icon.isVisible():
            self.icon.setVisible(shown)


def lines_for(work: list[tuple[Job, str]], now: object) -> list[str]:
    """Return a line about every job, e.g. "Recording “Emma”, 42 %, about 20 minutes left"."""
    return [tray_line(job, title, now) for job, title in work]  # type: ignore[arg-type]
