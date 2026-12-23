"""Something the service keeps, as the window shows it.

A change shows at once and is sent in the background. Until the service has agreed, what is on
screen is what we know from the service with our own changes on top. If one is refused, it alone
disappears again, and the user reads why. Changes to the same document are sent in order.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Generic, TypeVar

from PySide6.QtCore import QObject, Signal

from recitara.contract.errors import ChangedMeanwhileError
from recitara.desktop.bridge.link import Link
from recitara.ports import RecitaraError

if TYPE_CHECKING:
    from recitara.client import Client, Versioned

T = TypeVar("T")
A = TypeVar("A")

CHANGED_ELSEWHERE = (
    "This was changed somewhere else in the meantime. You now see the latest version. Please "
    "make your change again."
)


def _apart(answer: A | Versioned[A]) -> tuple[A, str | None]:
    """Take an answer apart: the value, and its version if it names one."""
    from recitara.client import Versioned  # It has been loaded by the time there are answers.

    if isinstance(answer, Versioned):
        return answer.value, answer.version
    return answer, None


class _Change(Generic[T]):
    """One of our changes that the service has not agreed to yet."""

    def __init__(self, expect: Callable[[T], T]) -> None:
        self.expect = expect


class Document(QObject, Generic[T]):
    """A value of the service: read, shown, changed.

    ``read`` may answer with the value or with a ``Versioned`` one. A version is sent along with
    every change, so that nothing is overwritten that somebody else did in the meantime.
    """

    changed = Signal()

    def __init__(
        self,
        link: Link,
        name: str,
        read: Callable[[Client], T | Versioned[T]],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._link = link
        self._name = name
        self._read = read
        self._known: T | None = None
        self._pending: list[_Change[T]] = []
        self._version: str | None = None
        self._parts: dict[str, str] = {}
        self._reading = False
        self._again = False
        self._steps = 0
        self._wanted = False
        self.problem: RecitaraError | None = None
        self.value: T | None = None

    @property
    def known(self) -> T | None:
        """What the service last agreed to, without our changes that are still on their way.

        A change that is sent as a whole, such as a character, is built on this when its turn
        comes. Built earlier, it would take back what the change in front of it has led to.
        """
        return self._known

    @property
    def wanted(self) -> bool:
        """Whether anybody has asked for it yet."""
        return self._wanted

    def want(self) -> T | None:
        """Return the value, and fetch it if nobody has done so yet."""
        if not self._wanted:
            self.refresh()
        return self.value

    def refresh(self) -> None:
        """Read it afresh. What is on screen stays until the answer is there."""
        self._wanted = True
        if self._reading:
            self._again = True
            return
        self._reading, self._again = True, False
        steps = self._steps
        self._link.ask(self._read, lambda answer: self._seen(answer, steps), self._unread)

    def refresh_if_wanted(self) -> None:
        """Read it afresh if somebody looks at it."""
        if self._wanted:
            self.refresh()

    def _seen(self, answer: T | Versioned[T], steps: int) -> None:
        self._reading = False
        if steps != self._steps:
            # It crossed a change of ours on its way, and may show the state before it.
            self.refresh()
            return
        self._known, version = _apart(answer)
        self._version = version or self._version
        self._parts.clear()
        self._show()
        if self._again:
            self.refresh()

    def _unread(self, error: RecitaraError) -> None:
        self._reading = False
        if self._again:
            # Something has changed since we asked, perhaps what was in the way.
            self.refresh()
            return
        self.problem = error
        self.changed.emit()

    def put(self, value: T) -> None:
        """Show a value we have from elsewhere, for instance from an answer to something else."""
        self._wanted = True
        self._steps += 1
        self._known, self._version = value, None
        self._parts.clear()
        self._show()

    def _show(self) -> None:
        value = self._known
        if value is not None:
            for change in self._pending:
                value = change.expect(value)
        # Saying "changed" for nothing would make lists build themselves anew under the mouse.
        if value != self.value or (self.problem and value is not None):
            self.value, self.problem = value, None
            self.changed.emit()

    def change(
        self,
        send: Callable[[Client, str | None], A | Versioned[A]],
        *,
        expect: Callable[[T], T] = lambda value: value,
        settle: Callable[[T, A], T],
        refused: Callable[[str], None],
        settled: Callable[[A], None] | None = None,
        part: str = "",
    ) -> None:
        """Make a change: show it at once, send it, and take it back if it is refused.

        ``send`` gets the client and the version the change is based on. ``expect`` says how the
        value will probably look, ``settle`` puts in what the service made of it. ``part`` names
        something inside that has a version of its own, as a character has within the cast.
        """
        change = _Change(expect)
        self._pending.append(change)
        self._steps += 1
        self._show()

        def work(client: Client) -> A | Versioned[A]:
            # Asked now and not before: the change in front of us led to a new version.
            return send(client, self._parts.get(part) or self._version)

        def agreed(answer: A | Versioned[A]) -> None:
            value, version = _apart(answer)
            self._steps += 1
            self._pending.remove(change)
            if part:
                # Our own change makes the version of the whole a thing of the past.
                self._version = None
                if version:
                    self._parts[part] = version
            else:
                self._version = version
                self._parts.clear()
            if self._known is not None:
                self._known = settle(self._known, value)
            self._show()
            if settled:
                settled(value)

        def taken_back(error: RecitaraError) -> None:
            self._steps += 1
            self._pending.remove(change)
            self._show()
            meanwhile = isinstance(error, ChangedMeanwhileError)
            refused(CHANGED_ELSEWHERE if meanwhile else str(error))
            self.refresh()

        self._link.ask(work, agreed, taken_back, lane=f"change {self._name}")
