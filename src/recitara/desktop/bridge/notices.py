"""Short messages that confirm what just happened."""

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QObject, QTimer, Slot
from PySide6.QtQml import QmlElement

from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_PLAIN_MS, _PROBLEM_MS = 5000, 12000
_WITH_ACTION_MS = 10000
"""Somebody has to read the sentence, understand it and find the button."""


@dataclass
class _Notice:
    key: int
    text: str
    problem: bool
    action: str
    run: Callable[[], None] | None
    timer: QTimer


@QmlElement
@QmlUncreatable("The window has one.")
class Notices(QObject):
    """The messages in the corner of the window."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._notices: list[_Notice] = []
        self._rows = Rows(("key", "text", "problem", "action"), key="key", parent=self)
        self._next = 1

    @Property(QObject, constant=True)
    def rows(self) -> QObject:
        """The messages, newest first."""
        return self._rows

    def tell(self, text: str, action: str = "", run: Callable[[], None] | None = None) -> None:
        """Confirm something, and perhaps offer to do one thing about it, such as undoing it."""
        self._add(text, action, run, problem=False)

    def problem(self, text: object) -> None:
        """Say that something the user started did not work."""
        self._add(str(text), "", None, problem=True)

    def _add(
        self, text: str, action: str, run: Callable[[], None] | None, *, problem: bool
    ) -> None:
        for same in [n for n in self._notices if n.text == text]:
            self.dismiss(same.key)
        key, self._next = self._next, self._next + 1
        timer = QTimer(self, singleShot=True)
        timer.setInterval(_WITH_ACTION_MS if action else _PROBLEM_MS if problem else _PLAIN_MS)
        timer.timeout.connect(lambda: self.dismiss(key))
        timer.start()
        self._notices.insert(0, _Notice(key, text, problem, action, run, timer))
        self._show()

    def _show(self) -> None:
        self._rows.show(
            [
                {"key": n.key, "text": n.text, "problem": n.problem, "action": n.action}
                for n in self._notices
            ]
        )

    @Slot(int)
    def dismiss(self, key: int) -> None:
        """Take a message away."""
        for notice in [n for n in self._notices if n.key == key]:
            notice.timer.stop()
            notice.timer.deleteLater()
            self._notices.remove(notice)
        self._show()

    @Slot(int)
    def act(self, key: int) -> None:
        """Do what a message offers."""
        run = next((n.run for n in self._notices if n.key == key), None)
        self.dismiss(key)
        if run:
            run()

    @Slot(int, bool)
    def hold(self, key: int, held: bool) -> None:
        """Keep a message for as long as the mouse is on it."""
        for notice in self._notices:
            if notice.key == key:
                if held:
                    notice.timer.stop()
                else:
                    notice.timer.start()
