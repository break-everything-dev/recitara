"""Background sounds and where they come from.

``docs/sounds.md`` explains the sources, the licence policy and how to add a sound.
"""

from collections.abc import Iterable
from pathlib import Path

from recitara.contract.downloads import SOUNDS, Download
from recitara.domain.base import Model
from recitara.paths import sounds_dir
from recitara.ports import NullProgress, Progress, SoundLibrary, SoundWish
from recitara.soundscape.catalogue import RecordingShop, load_catalogue
from recitara.soundscape.library import MatchingLibrary
from recitara.soundscape.prepare import REFERENCE_LUFS
from recitara.soundscape.shelf import Shelf
from recitara.soundscape.sound import RemoteFile
from recitara.soundscape.synth import synthetic_sounds
from recitara.soundscape.user_folder import user_sounds

__all__ = [
    "REFERENCE_LUFS",
    "SoundscapeConfig",
    "create_library",
    "fetch_all_sounds",
    "sounds_to_fetch",
]


class SoundscapeConfig(Model):
    """Where the library may look."""

    allow_download: bool = True
    user_folder: str = ""
    """A folder of the user's own sounds, searched first."""


def create_library(config: SoundscapeConfig | None = None) -> SoundLibrary:
    """Return the sound library: the user's folder, then recordings, then synthesis."""
    config = config or SoundscapeConfig()
    shelf = _shelf()
    shop = _shop(shelf, allow_download=config.allow_download)
    own = user_sounds(Path(config.user_folder).expanduser(), shelf) if config.user_folder else []
    return MatchingLibrary([*own, *shop.sounds(load_catalogue()), *synthetic_sounds(shelf)], shelf)


def sounds_to_fetch(library: SoundLibrary, wishes: Iterable[SoundWish] | None) -> Download | None:
    """Say what has to be fetched before these sounds can be heard; ``None``: every one there is.

    Nothing is, if the library does not know. It is an upper limit: not every sound that a script
    asks for finds its place in the chapter.
    """
    if not isinstance(library, MatchingLibrary):
        return None
    if wishes is None:
        files = [sound.file for sound in library.sounds if sound.file]
    else:
        chosen = {
            sound.id: sound.file
            for wish in wishes
            for sound in library.choose(wish.description, loop=wish.loop, seed=wish.seed)
        }
        files = [file for file in chosen.values() if file]
    return _described(files, everything=wishes is None)


def _described(files: list[RemoteFile], *, everything: bool) -> Download:
    missing = [file for file in files if not file.is_here()]
    counted = missing or files
    return Download(
        id=SOUNDS,
        name="all background sounds" if everything else "background sounds for this book",
        about="Rain, wind, clocks and the like, recorded and free of copyright.",
        size_mb=sum(file.size_mb for file in counted),
        hosts=tuple(sorted({file.host for file in counted})),
        here=not missing,
        at_most=not everything,
        state=f"{len(files) - len(missing)} of {len(files)} are here" if missing else "",
    )


def fetch_all_sounds(progress: Progress | None = None) -> None:
    """Fetch every recording of the catalogue that is not here yet."""
    _shop(_shelf(), allow_download=True).fetch(load_catalogue(), progress or NullProgress())


def _shelf() -> Shelf:
    return Shelf(sounds_dir() / "prepared")


def _shop(shelf: Shelf, *, allow_download: bool) -> RecordingShop:
    return RecordingShop(sounds_dir() / "recordings", shelf, allow_download=allow_download)
