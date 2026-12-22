"""Removes what a killed render could not clean up itself."""

import shutil
import time
from collections.abc import Iterable
from pathlib import Path

_ABANDONED_AFTER_S = 3600
"""A file that is being written changes all the time, so another render is never disturbed."""


def remove_leftovers(folder: Path, *patterns: str) -> None:
    """Delete files and folders matching ``patterns`` that nobody has touched for an hour."""
    abandoned = time.time() - _ABANDONED_AFTER_S
    for path in (path for pattern in patterns for path in folder.glob(pattern)):
        try:
            if max(p.stat().st_mtime for p in _with_contents(path)) > abandoned:
                continue
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
        except OSError:
            continue  # In use or already gone. The next render tries again.


def _with_contents(path: Path) -> Iterable[Path]:
    return [path, *path.rglob("*")] if path.is_dir() else [path]
