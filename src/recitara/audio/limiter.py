"""Keeps the peaks below a ceiling without anybody noticing."""

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

from recitara.audio.levels import from_db
from recitara.audio.loudness import oversampled_peaks
from recitara.domain.clip import Samples

_LOOKAHEAD_S = 0.004
_RELEASE_DB_PER_S = 25.0
"""Slow enough not to follow the single beats of a low voice, which would sound rough."""
_SAFETY_DB = 0.1
"""For what lies between the points of the oversampling filter."""


class Limiter:
    """A look-ahead true-peak limiter that takes a recording block by block.

    The gain starts to fall before a peak arrives and is where it must be exactly when the
    peak does, so nothing is clipped and no edge is added. ``process`` returns its output
    a few milliseconds late; ``finish`` returns the rest.
    """

    def __init__(self, sample_rate: int, *, gain_db: float, ceiling_dbtp: float) -> None:
        self._gain = from_db(gain_db)
        self._ceiling = from_db(ceiling_dbtp - _SAFETY_DB)
        self._half = max(8, round(_LOOKAHEAD_S * sample_rate))
        self._fall = _RELEASE_DB_PER_S / sample_rate
        self._margin = 3 * self._half
        self._held: Samples | None = None
        self._reduction = 0.0

    def process(self, block: Samples) -> Samples:
        """Take the next block and return what is ready."""
        if self._held is None:
            self._held = np.zeros((self._margin, *block.shape[1:]), dtype=np.float32)
        return self._advance(np.concatenate([self._held, block]))

    def finish(self) -> Samples:
        """Return the remaining samples."""
        if self._held is None:
            return np.zeros(0, dtype=np.float32)
        return self._advance(np.pad(self._held, _at_the_end(self._margin, self._held.ndim)))

    def _advance(self, held: Samples) -> Samples:
        """Finish everything in ``held`` but a margin at either end, which gives context."""
        start, end = self._margin, len(held) - self._margin
        if end <= start:
            self._held = held
            return held[:0]
        half = self._half
        peaks = oversampled_peaks(held, above=self._ceiling / self._gain) * self._gain
        needed_db = 20 * np.log10(np.maximum(peaks / self._ceiling, 1.0))
        # Hold the largest reduction over the look-ahead, let it go slowly, then average
        # over the same stretch: at every peak the average is at least what it needs.
        first, last = start - half, end + half
        ahead = maximum_filter1d(needed_db, 2 * half + 1)[first:last]
        slope = self._fall * np.arange(1, len(ahead) + 1)
        ahead[0] = max(ahead[0], self._reduction - self._fall)
        released = np.maximum.accumulate(ahead + slope) - slope
        self._reduction = float(released[end - first - half - 1])
        smooth = uniform_filter1d(released, 2 * half + 1)[half : half + end - start]
        gain = self._gain * 10 ** (-smooth / 20)
        self._held = held[end - self._margin :]
        body = held[start:end]
        return np.asarray(body * (gain if held.ndim == 1 else gain[:, None]), dtype=np.float32)


def _at_the_end(count: int, dimensions: int) -> list[tuple[int, int]]:
    return [(0, count), *([(0, 0)] * (dimensions - 1))]
