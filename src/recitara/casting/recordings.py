"""Where the recordings behind cloned voices are.

On disk a cast names them relative to its own folder, or to the folder of downloaded models, so
that a project can be renamed, moved or given away, and nobody's account name is written down.
Engines need real paths. The project converts once when it reads a cast and once when it saves.
"""

from collections.abc import Callable
from pathlib import Path, PureWindowsPath

from recitara.casting.archive import REFERENCE, map_voices, with_reference
from recitara.domain.cast import Cast
from recitara.domain.voice import EngineVoice
from recitara.paths import models_dir

_MODELS = "models:"
"""Marks a path relative to the models folder, wherever the user keeps that."""


def with_portable_recordings(cast: Cast, folder: Path) -> Cast:
    """Return ``cast`` as it should be stored in ``folder``, without absolute paths."""

    def portable(reference: str) -> str:
        path = Path(reference)
        if not path.is_absolute():
            return reference
        for root, prefix in ((folder, ""), (models_dir(), _MODELS)):
            if path.is_relative_to(root):
                return prefix + path.relative_to(root).as_posix()
        return reference

    return _map_references(cast, portable)


def with_located_recordings(cast: Cast, folder: Path) -> Cast:
    """Return ``cast``, as read from ``folder``, with paths that engines can open.

    Also repairs casts from before: a path into a folder that has been renamed, or that was
    on another computer, leads to the recording of the same name in the folders where
    recordings are kept.
    """

    def located(reference: str) -> str:
        root, relative = folder, reference
        if reference.startswith(_MODELS):
            root, relative = models_dir(), reference.removeprefix(_MODELS)
        path = Path(relative)
        if ".." in path.parts:
            return reference
        origin = PureWindowsPath(relative)  # understands the paths of every system
        if not origin.anchor:
            return str(root / path)
        if path.is_file():
            return reference
        moved = (home / origin.parent.name / origin.name for home in (folder, models_dir()))
        return next((str(place) for place in moved if place.is_file()), reference)

    return _map_references(cast, located)


def _map_references(cast: Cast, change: Callable[[str], str]) -> Cast:
    def changed(voice: EngineVoice) -> EngineVoice:
        reference = voice.params.get(REFERENCE)
        if not isinstance(reference, str) or not reference:
            return voice
        return with_reference(voice, change(reference))

    return map_voices(cast, changed)
