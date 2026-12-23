"""Writing files so that a crash, a full disk or a second process cannot corrupt them."""

import os
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from filelock import FileLock, Timeout

from recitara.contract.errors import BusyError

# The umask can only be read by setting it, which is not safe once threads are running.
_UMASK = os.umask(0o022)
os.umask(_UMASK)


def write_atomically(target: Path, data: bytes, *, private: bool = False) -> None:
    """Replace ``target`` in one step: readers see the old file or the new one.

    ``private`` keeps the file readable by its owner only, from its first byte on.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    # mkstemp creates the file with mode 0600, so a private file is never exposed.
    handle, name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
    temporary = Path(name)
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        if not private:
            temporary.chmod(0o666 & ~_UMASK)
        temporary.replace(target)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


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
