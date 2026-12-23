"""Finished takes on disk, so that a chapter is never spoken twice.

A take is stored under a hash of everything that shapes its sound. Change one line and one
line is recorded again.
"""

import hashlib
import json
import uuid
from dataclasses import astuple, dataclass, replace
from io import BytesIO
from pathlib import Path

import numpy as np
import soundfile

from recitara.domain.base import Model
from recitara.domain.clip import AudioClip
from recitara.domain.report import ClipReport
from recitara.ports import SpeechRequest
from recitara.render.leftovers import remove_leftovers
from recitara.render.nuance import Nuance

PIPELINE_VERSION = 4
"""Raise it whenever a change to the code alters how takes sound. They are then recorded again."""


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


@dataclass(frozen=True, slots=True)
class StoredTake:
    """A take as it is on disk."""

    take_id: str
    """Names this very recording. Asking for the same line again may give another one."""
    audio: Path
    clip: AudioClip
    record: TakeRecord


class ClipCache:
    """A folder of FLAC files, each with its record beside it."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder
        remove_leftovers(folder, "*/*.tmp")

    def load(self, key: str) -> StoredTake | None:
        """Return a take, or ``None`` if there is none or it cannot be read.

        A power cut or a full disk can leave half a file behind. Recording one line again
        costs seconds; stopping at the damage would cost the chapter.
        """
        audio = self._audio(key)
        try:
            record = TakeRecord.model_validate_json(self._record(key).read_bytes())
            data = audio.read_bytes()
            clip = _decoded(BytesIO(data))
        except (OSError, ValueError, soundfile.SoundFileError):
            return None
        return StoredTake(_take_id(key, data), audio, clip, record)

    def store(self, key: str, clip: AudioClip, record: TakeRecord) -> StoredTake:
        """Save a take. The record is written last: if it is there, so is the sound."""
        audio = self._audio(key)
        audio.parent.mkdir(parents=True, exist_ok=True)
        buffer = BytesIO()
        soundfile.write(buffer, clip.samples, clip.sample_rate, format="FLAC", subtype="PCM_24")
        data = buffer.getvalue()
        _write(audio, data)
        self.update(key, record)
        return StoredTake(_take_id(key, data), audio, clip, record)

    def update(self, key: str, record: TakeRecord) -> None:
        """Replace what is known about a take."""
        _write(self._record(key), record.model_dump_json().encode())

    def _audio(self, key: str) -> Path:
        return self._folder / key[:2] / f"{key}.flac"

    def _record(self, key: str) -> Path:
        return self._audio(key).with_suffix(".json")


def read_clip(path: Path) -> AudioClip:
    """Read a mono or stereo file."""
    return _decoded(path)


def take_key(request: SpeechRequest, nuance: Nuance, written: str) -> str:
    """Return the name under which the result of ``request`` is stored.

    ``written`` is the text on the page: the check compares with it, so it matters too.
    """
    voice = request.voice.model_dump(mode="json", exclude={"label"})
    delivery = request.delivery.model_dump(mode="json", exclude={"basis", "evidence"})
    facts = {
        "nuance": [*astuple(replace(nuance, tempo=1.0, level_db=0.0))],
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
    if request.sounds:  # Lines without any keep the names they had before there were some.
        facts["sounds"] = [[*astuple(said)] for said in request.sounds]
    text = json.dumps(facts, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def _decoded(source: Path | BytesIO) -> AudioClip:
    samples, rate = soundfile.read(source, dtype="float32")
    return AudioClip(np.asarray(samples, dtype=np.float32), int(rate))


def _take_id(key: str, data: bytes) -> str:
    return f"{key[:16]}-{hashlib.sha256(data).hexdigest()[:16]}"


def _write(target: Path, data: bytes) -> None:
    """Write a file so that it is either there completely or not at all."""
    temporary = target.with_name(f"{target.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_bytes(data)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
