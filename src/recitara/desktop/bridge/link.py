"""The wire to the service: asks in workers, and answers in the window's own thread.

Nothing here blocks the window. ``ask`` runs a call to the client in a worker and brings the
answer back; what the service tells without being asked arrives as signals. If the service goes
away, the client finds or starts it again, and ``state`` says so in the meantime.
"""

from __future__ import annotations

import logging
import threading
from collections import deque
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from enum import StrEnum
from typing import TYPE_CHECKING, Any, TypeAlias, TypeVar

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from recitara.contract.events import News
from recitara.ports import RecitaraError

if TYPE_CHECKING:
    # Only its types. The client brings a web library that takes a while to load, so the worker
    # that connects does it, while the window appears.
    from recitara.client import Client, ServiceLost

log = logging.getLogger(__name__)
A = TypeVar("A")

Connect: TypeAlias = "Callable[[], Client]"
_WORKERS = 4
"""Reading several things at once keeps a page quick; more would only queue in the service."""


class LinkState(StrEnum):
    """How things stand between the window and the service."""

    CONNECTING = "connecting"
    READY = "ready"
    LOST = "lost"
    """It went away by itself, and is being started again."""
    ENDED = "ended"
    """Somebody ended it. It starts again with the next thing we ask for."""
    FAILED = "failed"
    """It could not be started. ``problem`` says why."""


def connect() -> Client:
    """Find the service, or start it."""
    from recitara.client import connect as find

    return find()


class _Job:
    """Something to ask, and what to do with the answer."""

    def __init__(
        self,
        work: Callable[[Client], Any],
        then: Callable[[Any], None] | None,
        refused: Callable[[RecitaraError], None] | None,
        lane: str,
    ) -> None:
        self.work = work
        self.then = then
        self.refused = refused
        self.lane = lane
        self.answer: Any = None
        self.error: RecitaraError | None = None


class Link(QObject):
    """Everything between the window and the service goes through here."""

    news = Signal(object)
    """``News``: what changed. The first after a (re)connection says how everything is."""
    state_changed = Signal()

    _done = Signal(object)
    _heard = Signal(object)
    _connected = Signal(object)

    def __init__(self, connector: Connect = connect, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._connect = connector
        self._client: Client | None = None
        self._workers = ThreadPoolExecutor(_WORKERS, thread_name_prefix="ask")
        self._waiting: list[_Job] = []
        self._lanes: dict[str, deque[_Job]] = {}
        self._flying = 0
        self._after_all: Callable[[], None] | None = None
        self._closed = False
        self.state = LinkState.CONNECTING
        self.problem = ""
        # Emitted by workers, received here: Qt carries them over to this thread.
        self._done.connect(self._finish)
        self._heard.connect(self._hear)
        self._connected.connect(self._begin)

    # ---- connection ----

    @Slot()
    def start(self) -> None:
        """Look for the service, or start it. Answers come once it is there."""
        self._set(LinkState.CONNECTING)
        threading.Thread(target=self._reach, name="connect", daemon=True).start()

    def _reach(self) -> None:
        try:
            answer: object = self._connect()
        except RecitaraError as error:
            answer = error
        except Exception as error:
            log.exception("connecting to the service failed")
            answer = _our_fault(error)
        self._emit(self._connected, answer)

    @Slot(object)
    def _begin(self, answer: Client | RecitaraError) -> None:
        if isinstance(answer, RecitaraError):
            if not self._closed:
                self._set(LinkState.FAILED, str(answer))
            return
        if self._closed:
            answer.close()
            return
        if self._client:
            self._client.close()  # Or its listener would go on for ever.
        self._client = answer
        threading.Thread(target=self._listen, args=(answer,), name="events", daemon=True).start()
        self._set(LinkState.READY)
        waiting, self._waiting = self._waiting, []
        for job in waiting:
            self._submit(job)

    def _listen(self, client: Client) -> None:
        try:
            for item in client.events():
                self._emit(self._heard, item)
        except RecitaraError as error:
            # The service speaks another language than we do. Pages will say so, too.
            from recitara.client import ServiceLost

            self._emit(self._heard, ServiceLost(str(error), on_purpose=True))
        except Exception:
            log.exception("following the service failed")

    @Slot(object)
    def _hear(self, item: News | ServiceLost) -> None:
        if self._closed:
            return
        if isinstance(item, News):
            self._set(LinkState.READY)
            self.news.emit(item)
        else:
            self._set(LinkState.ENDED if item.on_purpose else LinkState.LOST, item.reason)

    def _set(self, state: LinkState, problem: str = "") -> None:
        if (state, problem) != (self.state, self.problem):
            self.state, self.problem = state, problem
            self.state_changed.emit()

    # ---- asking ----

    def ask(
        self,
        work: Callable[[Client], A],
        then: Callable[[A], None] | None = None,
        refused: Callable[[RecitaraError], None] | None = None,
        *,
        lane: str = "",
    ) -> None:
        """Run ``work`` in a worker, then ``then`` or ``refused`` in this thread.

        Work with the same ``lane`` is done one after the other, in the order it was asked for.
        """
        job = _Job(work, then, refused, lane)
        if self._closed:
            return
        if self._client is None:
            self._waiting.append(job)
        else:
            self._submit(job)

    def _submit(self, job: _Job) -> None:
        if job.lane:
            queue = self._lanes.setdefault(job.lane, deque())
            queue.append(job)
            if len(queue) > 1:
                return
        self._send(job)

    def _send(self, job: _Job) -> None:
        self._flying += 1
        self._workers.submit(self._work, job)

    def _work(self, job: _Job) -> None:
        assert self._client is not None
        try:
            job.answer = job.work(self._client)
        except RecitaraError as error:
            job.error = error
        except Exception as error:
            if not self._closed:
                log.exception("something asked of the service went wrong")
            job.error = _our_fault(error)
        self._emit(self._done, job)

    @Slot(object)
    def _finish(self, job: _Job) -> None:
        if self._closed:
            return
        self._flying -= 1
        try:
            if job.error is None:
                if job.then:
                    job.then(job.answer)
            elif job.refused:
                job.refused(job.error)
        finally:
            # Not earlier: the next in the lane may build on what this answer has just changed.
            if job.lane:
                self._advance(job.lane)

    def _advance(self, lane: str) -> None:
        queue = self._lanes[lane]
        queue.popleft()
        if queue:
            self._send(queue[0])
            return
        del self._lanes[lane]
        if not self._lanes:
            self._all_answered()

    def when_answered(self, then: Callable[[], None], patience_ms: int) -> None:
        """Call ``then`` once everything in the lanes has its answer, or after ``patience_ms``.

        Changes travel in lanes. Those behind the first are still here, and would be lost if we
        hung up now.
        """
        self._after_all = then
        if self._lanes:
            QTimer.singleShot(patience_ms, self._all_answered)
        else:
            self._all_answered()

    def _all_answered(self) -> None:
        then, self._after_all = self._after_all, None
        if then:
            then()

    def _emit(self, signal: Any, value: object) -> None:
        """Send something to the window's thread, unless the window is gone by now."""
        if self._closed and signal is not self._connected:
            return
        try:
            signal.emit(value)
        except RuntimeError:  # Qt has taken its side of us apart already.
            log.debug("an answer came after the end")

    @property
    def busy(self) -> bool:
        """Whether an answer is on its way. For tests."""
        return bool(self._flying or self._waiting)

    def close(self) -> None:
        """Hang up. Answers that are still on their way are forgotten."""
        if self._closed:
            return
        self._closed = True
        if self._client:
            self._client.close()
        self._workers.shutdown(wait=False, cancel_futures=True)


def _our_fault(error: Exception) -> RecitaraError:
    return RecitaraError(
        f"Something went wrong inside of Recitara ({type(error).__name__}). Please report it; "
        "the log has the details."
    )
