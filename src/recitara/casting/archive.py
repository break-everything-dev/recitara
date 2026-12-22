"""Casts as files that can be given away: ``*.cast.zip``.

The archive holds ``cast.json`` and, for cloned voices, the recordings they are based on.
It may come from a stranger, so nothing in it is trusted: not its names, not its sizes.
"""

import hashlib
import json
import zipfile
import zlib
from collections.abc import Callable
from pathlib import Path

from pydantic import ValidationError

from recitara.domain.cast import CAST_SCHEMA_VERSION, Cast
from recitara.domain.voice import EngineVoice
from recitara.ports import RecitaraError

_CAST_FILE = "cast.json"
_RECORDINGS = "voices/"
REFERENCE = "reference_audio"
_AUDIO = frozenset((".wav", ".flac", ".mp3", ".ogg", ".opus", ".m4a", ".aac"))
_MOST_JSON_BYTES = 20_000_000
_MOST_RECORDING_BYTES = 100_000_000
_MOST_RECORDINGS = 1000


class CastFileError(RecitaraError):
    """A cast file could not be written or read."""


def export_cast(cast: Cast, target: Path) -> Path:
    """Write a portable ``*.cast.zip``: the dictionary plus any reference recordings."""
    names: dict[Path, str] = {}

    def pack(voice: EngineVoice) -> EngineVoice:
        reference = voice.params.get(REFERENCE)
        if not isinstance(reference, str) or not reference:
            return voice
        source = Path(reference)
        if not source.is_file():
            raise CastFileError(
                f"The recording behind the voice '{voice.label or voice.engine}' is missing: "
                f"{source.name}. Choose another recording or voice, then export again."
            )
        names.setdefault(source, f"{_RECORDINGS}{len(names) + 1:03d}{source.suffix.lower()}")
        return with_reference(voice, names[source])

    portable = map_voices(cast, pack)
    target.parent.mkdir(parents=True, exist_ok=True)
    unfinished = target.with_name(target.name + ".part")
    try:
        with zipfile.ZipFile(unfinished, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(_CAST_FILE, portable.model_dump_json(indent=2))
            for source, name in names.items():
                archive.write(source, name)
        unfinished.replace(target)
    except OSError as error:
        unfinished.unlink(missing_ok=True)
        raise CastFileError(f"The cast could not be saved to {target.name}: {error}") from error
    return target


def import_cast(source: Path, voices_dir: Path) -> Cast:
    """Read a ``*.cast.zip`` or bare ``cast.json``; recordings go into ``voices_dir``."""
    if not source.is_file():
        raise CastFileError(f"There is no file {source.name}.")
    if not zipfile.is_zipfile(source):
        if source.stat().st_size > _MOST_JSON_BYTES:
            raise CastFileError(f"{source.name} is far too large to be a cast.")
        return map_voices(_parse(source.read_bytes(), source.name), _without_recording)
    try:
        with zipfile.ZipFile(source) as archive:
            cast = _parse(_read(archive, _CAST_FILE, _MOST_JSON_BYTES), source.name)
            return map_voices(cast, _Unpacker(archive, voices_dir))
    except (zipfile.BadZipFile, zlib.error, NotImplementedError, RuntimeError, EOFError) as error:
        raise CastFileError(f"{source.name} is damaged or encrypted: {error}") from error


class _Unpacker:
    """Copies the recordings a cast refers to out of its archive.

    Files are named after their contents, never after what the archive calls them, so an
    entry named '../../.bashrc' cannot go anywhere, and importing twice adds nothing.
    """

    def __init__(self, archive: zipfile.ZipFile, folder: Path) -> None:
        self._archive = archive
        self._folder = folder
        self._unpacked: dict[str, Path] = {}

    def __call__(self, voice: EngineVoice) -> EngineVoice:
        reference = voice.params.get(REFERENCE)
        if not isinstance(reference, str) or not reference:
            return voice
        if reference not in self._unpacked:
            self._unpacked[reference] = self._unpack(reference)
        return with_reference(voice, str(self._unpacked[reference]))

    def _unpack(self, name: str) -> Path:
        suffix = Path(name).suffix.lower()
        if not name.startswith(_RECORDINGS) or suffix not in _AUDIO:
            raise CastFileError(f"The cast refers to something that is not a recording: {name}")
        if len(self._unpacked) >= _MOST_RECORDINGS:
            raise CastFileError("The cast contains an implausible number of recordings.")
        content = _read(self._archive, name, _MOST_RECORDING_BYTES)
        path = self._folder / f"{hashlib.sha256(content).hexdigest()[:16]}{suffix}"
        if not path.exists():
            self._folder.mkdir(parents=True, exist_ok=True)
            unfinished = path.with_name(path.name + ".part")
            unfinished.write_bytes(content)
            unfinished.replace(path)
        return path


def _read(archive: zipfile.ZipFile, name: str, limit: int) -> bytes:
    """Return an entry's contents, stopping at ``limit`` whatever size it claims to have."""
    try:
        with archive.open(name) as entry:
            content = entry.read(limit + 1)
    except KeyError:
        raise CastFileError(f"The cast file is incomplete: {name} is missing.") from None
    if len(content) > limit:
        raise CastFileError(f"The cast file contains an oversized entry: {name}")
    return content


def _parse(content: bytes, name: str) -> Cast:
    try:
        data = json.loads(content)
    except (ValueError, RecursionError) as error:
        raise CastFileError(f"{name} is not a cast: it is neither a zip nor JSON.") from error
    version = data.get("schema_version") if isinstance(data, dict) else None
    if isinstance(version, int) and version > CAST_SCHEMA_VERSION:
        raise CastFileError(f"{name} was made by a newer version of Recitara. Please update.")
    try:
        return Cast.model_validate(data)
    except ValidationError as error:
        first = error.errors()[0]
        place = " → ".join(str(part) for part in first["loc"])
        raise CastFileError(f"{name} is not a valid cast: {place}: {first['msg']}") from error


def _without_recording(voice: EngineVoice) -> EngineVoice:
    if voice.params.get(REFERENCE):
        # A bare path would point into somebody else's computer, or be a trap in ours.
        raise CastFileError(
            "This cast uses recorded voices, and a plain cast.json does not contain the "
            "recordings. Export the cast from the other book as a .cast.zip instead."
        )
    return voice


def with_reference(voice: EngineVoice, reference: str) -> EngineVoice:
    """Return ``voice`` resting on another recording."""
    return voice.model_copy(update={"params": {**voice.params, REFERENCE: reference}})


def map_voices(cast: Cast, change: Callable[[EngineVoice], EngineVoice]) -> Cast:
    """Return ``cast`` with ``change`` applied to every voice, phases included."""

    def changed(voices: dict[str, EngineVoice]) -> dict[str, EngineVoice]:
        return {engine: change(voice) for engine, voice in voices.items()}

    characters = tuple(
        character.model_copy(
            update={
                "voices": changed(character.voices),
                "phases": tuple(
                    phase.model_copy(update={"voices": changed(phase.voices)})
                    for phase in character.phases
                ),
            }
        )
        for character in cast.characters
    )
    return cast.model_copy(update={"characters": characters})
