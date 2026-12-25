"""The background service as an object."""

from collections.abc import Iterator
from dataclasses import dataclass

from recitara.client.calls import ServiceGoneError, at, understood
from recitara.client.cast import CastCalls
from recitara.client.jobs import JobCalls
from recitara.client.production import ProductionCalls
from recitara.client.projects import ProjectCalls
from recitara.client.script import ScriptCalls
from recitara.client.services import ServiceCalls
from recitara.client.trash import TrashCalls
from recitara.client.words import WordCalls
from recitara.contract.events import Farewell, News
from recitara.ports import RecitaraError

_LONGEST_PAUSE_S = 15.0


@dataclass(frozen=True, slots=True)
class ServiceLost:
    """The service went away. ``events`` goes on by itself once there is one again."""

    reason: str
    on_purpose: bool
    """Somebody ended it. It is not started again until somebody asks for something."""


class Client(
    ProjectCalls,
    TrashCalls,
    CastCalls,
    WordCalls,
    ScriptCalls,
    ProductionCalls,
    ServiceCalls,
    JobCalls,
):
    """One method for every route. Get one from ``connect``.

    It may be used from several threads. Every method blocks until the answer is there and
    raises a ``RecitaraError`` with a sentence for the user if something goes wrong: the same
    classes as if the work were done here (``recitara.contract.errors``). If the service has
    ended in the meantime, the next call starts it again.
    """

    def events(self) -> Iterator[News | ServiceLost]:
        """Yield what changes, for as long as the client is open.

        The first ``News`` after a (re)connection is ``complete``: it says how everything is.
        A service that crashed is started again. Run this in a thread of its own; ``close``
        ends it at once. While somebody listens, the service does not end by itself.
        """
        while not self._closed.is_set():
            lost = ServiceLost("The background service stopped unexpectedly.", on_purpose=False)
            try:
                for name, data in self._stream(at("events")):
                    if name == "farewell":
                        reason = understood(Farewell, data).reason
                        lost = ServiceLost(reason, on_purpose=True)
                    else:
                        yield understood(News, data)
            except ServiceGoneError:
                pass
            if not self._closed.is_set():
                yield lost
                self._find_again(start=not lost.on_purpose)

    def _find_again(self, *, start: bool) -> None:
        """Return once there is a service, or when the client is closed."""
        old, pause = self._line, 0.5
        while not self._closed.wait(pause):
            try:
                self._renewed(old, start=start)
            except RecitaraError:
                # Somebody may start one tomorrow. One that cannot start is tried less often.
                pause = min(_LONGEST_PAUSE_S, pause * 2) if start else 1.0
            else:
                return
