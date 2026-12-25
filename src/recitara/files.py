"""Writing files so that a crash, a full disk or a second process cannot corrupt them."""

import errno
import os
import shutil
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import TypeVar

from filelock import FileLock, Timeout

from recitara.contract.errors import BusyError

T = TypeVar("T")

# The umask can only be read by setting it, which is not safe once threads are running.
_UMASK = os.umask(0o022)
os.umask(_UMASK)

DELETING = ".deleting-"
"""Begins the name of a folder that is only half there: it may be deleted at any time."""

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


def move_folder(source: Path, target: Path) -> None:
    """Move a folder as a whole: at any moment it is in one place or in the other.

    Windows refuses while a program has a file in it open. Then nothing has changed, and the
    error says so. ``shutil.move`` would copy what it cannot move and leave half of it behind.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        _patiently(lambda: source.rename(target))
    except PermissionError as error:
        raise BusyError(
            f"The folder {source} cannot be moved. Probably a program has one of its files open. "
            "Close it and try again; nothing has been changed."
        ) from error
    except OSError as error:
        if error.errno != errno.EXDEV:
            raise
        _move_to_another_disk(source, target)


def _move_to_another_disk(source: Path, target: Path) -> None:
    """Copy first, under a name that marks it as rubbish until it is complete."""
    copy, gone = _on_its_way_out(target), _on_its_way_out(source)
    try:
        shutil.copytree(source, copy, symlinks=True, dirs_exist_ok=True)
        source.rename(gone)
    except BaseException:
        shutil.rmtree(copy, ignore_errors=True)
        raise
    copy.rename(target)
    shutil.rmtree(gone, ignore_errors=True)


def _on_its_way_out(folder: Path) -> Path:
    return folder.with_name(f"{DELETING}{folder.name}")


def delete_folder(folder: Path) -> None:
    """Delete a folder. If that is interrupted, what is left has a name that says what it is."""
    if not folder.name.startswith(DELETING):
        gone = _on_its_way_out(folder)
        move_folder(folder, gone)
        folder = gone
    if folder.is_symlink():  # Somebody keeps this book on another disk.
        link, folder = folder, folder.resolve()
        link.unlink()
    try:
        shutil.rmtree(folder)
    except OSError as error:
        raise BusyError(
            f"Not everything could be deleted: {error.strerror or error} ({error.filename}). "
            "Close the program that uses it and try again."
        ) from error


def size_of(folder: Path) -> int:
    """Return how many bytes the files in a folder have together."""
    total = 0
    for where, _, names in os.walk(folder):
        for name in names:
            with suppress(OSError):  # It may be gone by now.
                total += (Path(where) / name).stat(follow_symlinks=False).st_size
    return total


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
