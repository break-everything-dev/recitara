"""Background sounds and where they come from."""

from recitara.domain.base import Model
from recitara.ports import SoundLibrary


class SoundscapeConfig(Model):
    """Where the library may look."""

    allow_download: bool = True
    user_folder: str = ""
    """A folder of the user's own sounds, searched first."""


def create_library(config: SoundscapeConfig | None = None) -> SoundLibrary:
    """Return the sound library: the user's folder, then recordings, then synthesis."""
    raise NotImplementedError
