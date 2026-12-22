"""Gets sounds from the library and remembers which it could not get."""

import numpy as np

from recitara.audio.loudness import integrated_loudness
from recitara.ports import SoundAsset, SoundLibrary


class Props:
    """A sound library that only hands out what can be heard, and notes what is missing."""

    def __init__(self, library: SoundLibrary) -> None:
        self._library = library
        self._found: dict[tuple[str, bool, int], SoundAsset | None] = {}

    def find(self, description: str, *, loop: bool, seed: int = 0) -> SoundAsset | None:
        """Return the best match, or ``None`` if there is none or it is silent."""
        wish = (description, loop, seed)
        if wish not in self._found:
            asset = self._library.find(description, loop=loop, seed=seed)
            self._found[wish] = asset if asset is not None and _is_audible(asset) else None
        return self._found[wish]

    @property
    def missing(self) -> tuple[str, ...]:
        """Descriptions for which nothing was found, in the order they were asked for."""
        wanted = [wish[0] for wish, asset in self._found.items() if asset is None]
        return tuple(dict.fromkeys(wanted))


def _is_audible(asset: SoundAsset) -> bool:
    return bool(np.isfinite(integrated_loudness(asset.clip.samples, asset.clip.sample_rate)))
