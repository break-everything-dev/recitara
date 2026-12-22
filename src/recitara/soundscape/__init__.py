"""Background sounds and where they come from.

``docs/sounds.md`` explains the sources, the licence policy and how to add a sound.
"""

from pathlib import Path

from recitara.domain.base import Model
from recitara.paths import sounds_dir
from recitara.ports import SoundLibrary
from recitara.soundscape.catalogue import RecordingShop, load_catalogue
from recitara.soundscape.library import MatchingLibrary
from recitara.soundscape.loudness import REFERENCE_LUFS
from recitara.soundscape.shelf import Shelf
from recitara.soundscape.synth import synthetic_sounds
from recitara.soundscape.user_folder import user_sounds

__all__ = ["REFERENCE_LUFS", "SoundscapeConfig", "create_library"]


class SoundscapeConfig(Model):
    """Where the library may look."""

    allow_download: bool = True
    user_folder: str = ""
    """A folder of the user's own sounds, searched first."""


def create_library(config: SoundscapeConfig | None = None) -> SoundLibrary:
    """Return the sound library: the user's folder, then recordings, then synthesis."""
    config = config or SoundscapeConfig()
    shelf = Shelf(sounds_dir() / "prepared")
    shop = RecordingShop(sounds_dir() / "recordings", shelf, allow_download=config.allow_download)
    own = user_sounds(Path(config.user_folder).expanduser(), shelf) if config.user_folder else []
    return MatchingLibrary([*own, *shop.sounds(load_catalogue()), *synthetic_sounds(shelf)], shelf)
