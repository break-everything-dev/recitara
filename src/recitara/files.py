"""Writing files so that a crash, a full disk or a second process cannot corrupt them."""

import os
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TypeVar

from filelock import FileLock, Timeout

from recitara.contract.errors import BusyError

T = TypeVar("T")

# The umask can only be read by setting it, which is not safe once threads are running.
_UMASK = os.umask(0o022)
os.umask(_UMASK)

_PATIENCE_S = 3.0 if os.name == "nt" else 0.0
"""How long to wait for somebody who has the same file open. Only Windows minds."""


def write_atomically(
    target: Path, data: bytes, *, private: bool = False, lasting: bool = True
) -> None:
    """Replace ``target`` in one step: readers see the old file or the new one.

    ``private`` keeps the file readable by its owner only, from its first byte on. ``lasting``
    waits until the disk has it, so that not even a power cut leaves an empty one. On a busy disk
    that can take a second: too long for the thread of a window, or for thousands of clips.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    # mkstemp creates the file with mode 0600, so a private file is never exposed.
    handle, name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
    temporary = Path(name)
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(data)
            if lasting:
                file.flush()
                os.fsync(file.fileno())
        if not private:
            temporary.chmod(0o666 & ~_UMASK)
        _patiently(lambda: temporary.replace(target))
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def read_replaceable(source: Path) -> bytes:
    """Read a file that ``write_atomically`` may be replacing at this very moment."""
    return _patiently(source.read_bytes)


def _patiently(action: Callable[[], T]) -> T:
    """Read or replace a file that somebody else is replacing or reading.

    Windows refuses the one during the other. The window reads what a job has just written, so
    that happens, and it is over in a moment.
    """
    deadline = time.monotonic() + _PATIENCE_S
    while True:
        try:
            return action()
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.02)


@contextmanager
def exclusive(lock_file: Path, *, wait_s: float, busy: str) -> Iterator[None]:
    """Hold a lock that also works between processes. Raise ``BusyError(busy)`` if taken."""
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    lock = FileLock(lock_file)
    try:
        lock.acquire(timeout=wait_s)
    except Timeout:
        raise BusyError(busy) from None
    try:
        yield
    finally:
        lock.release()
