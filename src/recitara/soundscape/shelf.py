"""Keeps prepared sounds on disk, so the work is done once."""

import hashlib
import re
from collections.abc import Callable
from pathlib import Path
from uuid import uuid4

import soundfile

from recitara.audio.resample import WORKING_RATE as RATE
from recitara.domain.clip import Samples

PREPARATION = 2
"""Raise this when preparation or synthesis changes, so that old files are not reused."""


class Shelf:
    """A folder of FLAC files named after what went into them."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def get(self, name: str, ingredients: object, make: Callable[[], Samples]) -> Samples:
        """Return the sound made from ``ingredients``, making it if it is not there yet."""
        digest = hashlib.sha256(repr((PREPARATION, ingredients)).encode()).hexdigest()[:12]
        path = self._folder / f"{re.sub(r'[^a-z0-9]+', '-', name.lower())[:60]}-{digest}.flac"
        if not path.exists():
            self._folder.mkdir(parents=True, exist_ok=True)
            unfinished = path.with_suffix(f".{uuid4().hex}.part")
            soundfile.write(unfinished, make(), RATE, format="FLAC", subtype="PCM_24")
            unfinished.replace(path)
        # Read back even if it was just made, so that the first time is no different from
        # the next, down to the last bit.
        samples: Samples = soundfile.read(path, dtype="float32", always_2d=True)[0]
        return samples
