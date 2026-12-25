"""The near side of a worker: starts an engine's process and talks to it."""

import contextlib
import json
import queue
import subprocess
import threading
import time
from collections import deque
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import IO, Any

from recitara.ports import CancelledByUserError, RecitaraError

_GUEST = Path(__file__).with_name("guest.py")
_POLL_S = 0.5
_LAST_WORDS = 12
"""Lines of the engine's own output to quote when it dies."""


class WorkerError(RecitaraError):
    """The engine's process reported a problem, died or stopped answering."""


class WorkerCrashError(WorkerError):
    """The process is gone. Asking again starts a new one."""


class Worker:
    """A process that answers one request at a time. Starts on first use.

    If it dies or hangs it is cleared away, so that the next request gets a fresh one.
    ``close`` may be called from another thread, to stop a request that takes too long. Only one
    that ``may_go_online`` can reach other computers.
    """

    def __init__(
        self,
        name: str,
        python: Path,
        script: Path,
        environment: Mapping[str, str],
        *,
        may_go_online: bool = False,
    ) -> None:
        self._name = name
        self._command = [str(python), "-I", str(_GUEST), str(script)]
        if may_go_online:
            self._command.append("--may-go-online")
        self._environment = dict(environment)
        self._process: subprocess.Popen[str] | None = None
        self._replies: queue.Queue[str | None] = queue.Queue()
        self._log: deque[str] = deque(maxlen=_LAST_WORDS)
        self._reading: threading.Thread | None = None
        self._number = 0
        self._stopped = threading.Event()

    def call(
        self,
        method: str,
        params: Mapping[str, Any],
        *,
        timeout_s: float,
        while_waiting: Callable[[], None] | None = None,
    ) -> dict[str, Any]:
        """Send a request and wait for its result.

        ``while_waiting`` is called about twice a second. If it raises, for instance
        because the user cancelled, the process is stopped.
        """
        self._stopped.clear()
        process = self._running()
        self._number += 1
        request = {"id": self._number, "method": method, "params": dict(params)}
        try:
            assert process.stdin is not None
            process.stdin.write(json.dumps(request) + "\n")
            process.stdin.flush()
            reply = self._wait(timeout_s, while_waiting)
        except (BrokenPipeError, OSError) as error:
            raise self._crashed() from error
        except BaseException:
            self._discard()  # it is still busy with a request nobody is waiting for
            raise
        if "error" in reply:
            raise WorkerError(f"{self._name} could not do it: {reply['error']}")
        result: dict[str, Any] = reply.get("result") or {}
        return result

    def close(self) -> None:
        """Stop the process. A request in progress ends with ``CancelledByUserError``."""
        self._stopped.set()
        self._discard()

    def _discard(self) -> None:
        process, self._process = self._process, None
        if process is None:
            return
        with contextlib.suppress(OSError):
            if process.stdin:
                process.stdin.close()
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    def _running(self) -> subprocess.Popen[str]:
        if self._process is not None and self._process.poll() is None:
            return self._process
        self._discard()
        self._replies = queue.Queue()
        self._log.clear()
        self._process = subprocess.Popen(
            self._command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=self._environment,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        replies, log = self._replies, self._log
        _listen(self._process.stdout, replies.put, at_end=lambda: replies.put(None))
        self._reading = _listen(self._process.stderr, log.append)
        return self._process

    def _wait(self, timeout_s: float, while_waiting: Callable[[], None] | None) -> dict[str, Any]:
        deadline = time.monotonic() + timeout_s
        while True:
            try:
                line = self._replies.get(timeout=_POLL_S)
            except queue.Empty:
                self._raise_if_stopped()
                if while_waiting:
                    while_waiting()
                if time.monotonic() > deadline:
                    raise WorkerError(
                        f"{self._name} did not answer within {timeout_s / 60:.0f} minutes."
                    ) from None
                continue
            if line is None:
                self._raise_if_stopped()
                raise self._crashed()
            reply: dict[str, Any] = json.loads(line)
            if reply["id"] == self._number:
                return reply

    def _raise_if_stopped(self) -> None:
        if self._stopped.is_set():
            raise CancelledByUserError(f"{self._name} was stopped.")

    def _crashed(self) -> WorkerCrashError:
        code = self._process.wait(timeout=5) if self._process else None
        if self._reading:
            self._reading.join(timeout=2)  # Its last words may still be on their way.
        self._discard()
        reason = "it ran out of memory" if code in (-9, 137) else f"exit code {code}"
        words = "\n".join(self._log)
        return WorkerCrashError(f"{self._name} stopped unexpectedly ({reason}).\n{words}".strip())


def _listen(
    stream: IO[str] | None, take: Callable[[str], None], at_end: Callable[[], None] | None = None
) -> threading.Thread:
    """Drain ``stream`` in the background, so that the process never blocks on a full pipe."""

    def drain() -> None:
        for line in stream or ():
            take(line.rstrip("\n"))
        if at_end:
            at_end()

    thread = threading.Thread(target=drain, daemon=True)
    thread.start()
    return thread
