"""Finished takes on disk, so that a chapter is never spoken twice.

A take is stored under a hash of everything that shapes its sound. Change one line and one
line is recorded again.
"""

import hashlib
import json
import uuid
from pathlib import Path

import numpy as np
import soundfile

from recitara.domain.base import Model
from recitara.domain.clip import AudioClip
from recitara.domain.report import ClipReport
from recitara.ports import SpeechRequest

PIPELINE_VERSION = 1
"""Raise it whenever a change to the code alters how takes sound."""


class Anchor(Model):
    """A character of the take's text and the moment it is spoken."""

    offset: int
    time_s: float


class TakeRecord(Model):
    """What we know about a stored take."""

    report: ClipReport
    checked_with: str
    """Identifies recogniser and strictness; another combination means checking again."""
    loudness_lufs: float
    anchors: tuple[Anchor, ...]
    timed_by_ear: bool = False
    """Whether ``anchors`` come from a recogniser instead of an estimate."""


class ClipCache:
    """A folder of FLAC files, each with its record beside it."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def load(self, key: str) -> TakeRecord | None:
        """Return the record of a take, or ``None`` if there is no intact one."""
        record = self._record(key)
        if not record.exists() or not self.audio(key).exists():
            return None
        return TakeRecord.model_validate_json(record.read_bytes())

    def audio(self, key: str) -> Path:
        """Return where the sound of a take is."""
        return self._folder / key[:2] / f"{key}.flac"

    def store(self, key: str, clip: AudioClip, record: TakeRecord) -> None:
        """Save a take. The record is written last: if it is there, so is the sound."""
        audio = self.audio(key)
        audio.parent.mkdir(parents=True, exist_ok=True)
        temporary = audio.with_name(f"{key}.{uuid.uuid4().hex}.tmp")
        soundfile.write(temporary, clip.samples, clip.sample_rate, format="FLAC", subtype="PCM_24")
        temporary.replace(audio)
        self.update(key, record)

    def update(self, key: str, record: TakeRecord) -> None:
        """Replace what is known about a take."""
        target = self._record(key)
        temporary = target.with_name(f"{key}.{uuid.uuid4().hex}.tmp")
        temporary.write_text(record.model_dump_json(), encoding="utf-8")
        temporary.replace(target)

    def _record(self, key: str) -> Path:
        return self.audio(key).with_suffix(".json")


def read_clip(path: Path) -> AudioClip:
    """Read a mono or stereo file."""
    samples, rate = soundfile.read(path, dtype="float32")
    return AudioClip(np.asarray(samples, dtype=np.float32), int(rate))


def take_key(request: SpeechRequest, written: str) -> str:
    """Return the name under which the result of ``request`` is stored.

    ``written`` is the text on the page: the check compares with it, so it matters too.
    """
    voice = request.voice.model_dump(mode="json", exclude={"label"})
    delivery = request.delivery.model_dump(mode="json", exclude={"basis", "evidence"})
    facts = {
        "pipeline": PIPELINE_VERSION,
        "voice": voice,
        "delivery": delivery,
        "text": request.text,
        "written": written,
        "before": request.previous_text,
        "after": request.next_text,
        "language": request.language,
        "seed": request.seed,
    }
    text = json.dumps(facts, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()
