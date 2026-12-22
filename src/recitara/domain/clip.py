"""Audio in memory."""

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

Samples = npt.NDArray[np.float32]


@dataclass(frozen=True, slots=True)
class AudioClip:
    """Float samples in [-1, 1]: shape ``(n,)`` for mono or ``(n, 2)`` for stereo."""

    samples: Samples
    sample_rate: int

    @property
    def duration_s(self) -> float:
        """Length in seconds."""
        return float(len(self.samples)) / self.sample_rate
