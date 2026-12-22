"""The user's own sounds: any folder of audio files.

A file is found by its name ("Old church bell.wav"). A JSON file of the same name next to
it can say more: ``{"title", "tags", "licence", "author", "source", "loop"}``, all optional.
"""

import logging
from pathlib import Path

from pydantic import ConfigDict, ValidationError

from recitara.domain.base import Model
from recitara.domain.clip import Samples
from recitara.soundscape.decode import UnreadableSoundError, decode_stereo, duration_s
from recitara.soundscape.looping import seamless_loop
from recitara.soundscape.matching import Tags, is_sound
from recitara.soundscape.prepare import finish_bed, finish_event
from recitara.soundscape.shelf import Shelf
from recitara.soundscape.sound import Sound, SoundUnavailableError

_LOG = logging.getLogger(__name__)
_SUFFIXES = {".wav", ".flac", ".ogg", ".oga", ".opus", ".mp3", ".m4a", ".aac", ".aif", ".aiff"}
_BED_FROM_S = 12.0


class Sidecar(Model):
    """What the user says about a sound."""

    # The user may keep other notes in these files; they are none of our business.
    model_config = ConfigDict(extra="ignore", frozen=True)

    title: str = ""
    tags: tuple[str, ...] = ()
    licence: str = ""
    author: str = ""
    source: str = ""
    loop: bool | None = None


def user_sounds(folder: Path, shelf: Shelf) -> list[Sound]:
    """Offer every readable audio file in ``folder`` and its subfolders."""
    if not folder.is_dir():
        _LOG.warning("The folder for your own sounds does not exist: %s", folder)
        return []
    offers = []
    for path in sorted(folder.rglob("*")):
        if path.suffix.lower() in _SUFFIXES and path.is_file():
            try:
                offers.append(_offer(path, folder, shelf))
            except UnreadableSoundError as error:
                _LOG.warning("Skipped one of your sounds: %s", error)
    return offers


def _offer(path: Path, folder: Path, shelf: Shelf) -> Sound:
    about = _sidecar(path)
    loops = about.loop if about.loop is not None else duration_s(path) >= _BED_FROM_S
    name = about.title or path.stem.replace("_", " ").replace("-", " ").strip()
    return Sound(
        id=f"user:{path.relative_to(folder).as_posix()}",
        title=name,
        tags=_tags(name, path.stem, *about.tags),
        loops=loops,
        load=lambda _seed: _load(path, loops=loops, shelf=shelf),
        licence=about.licence or "Supplied by the user",
        author=about.author,
        source_url=about.source,
        preference=1.0,
    )


def _tags(*texts: str) -> Tags:
    """File names say too much rather than too little, so each sound in them also counts alone."""
    whole = Tags.of(texts)
    alone = {frozenset({c}) for phrase in whole.phrases for c in phrase if is_sound(c)}
    return Tags(phrases=(*whole.phrases, *sorted(alone, key=sorted)), heard=frozenset())


def _sidecar(path: Path) -> Sidecar:
    beside = path.with_suffix(".json")
    if not beside.exists():
        return Sidecar()
    try:
        return Sidecar.model_validate_json(beside.read_bytes())
    except ValidationError as error:
        problem = error.errors()[0]
        _LOG.warning("Ignored %s: %s", beside.name, problem["msg"])
        return Sidecar()


def _load(path: Path, *, loops: bool, shelf: Shelf) -> Samples:
    def make() -> Samples:
        samples = decode_stereo(path, width=0.5 if loops else 0.3)
        return finish_bed(seamless_loop(samples)) if loops else finish_event(samples)

    try:
        stamp = path.stat()
        return shelf.get(path.stem, (str(path), stamp.st_size, stamp.st_mtime_ns, loops), make)
    except (OSError, UnreadableSoundError) as error:
        raise SoundUnavailableError(str(error)) from error
