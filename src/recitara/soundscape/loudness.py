"""How loud a sound seems, after ITU-R BS.1770-4.

Every asset is brought to ``REFERENCE_LUFS``, so a mixer can treat "5 %" the same for rain
and for a church bell. Measured at 48 kHz on both channels together, as the standard says.
"""

import numpy as np
import numpy.typing as npt
from scipy.signal import lfilter

from recitara.domain.clip import Samples

REFERENCE_LUFS = -23.0
"""Loudness of every prepared asset: integrated for beds, loudest moment for events."""

RATE = 48_000
"""Sample rate of every prepared asset."""

_SILENCE_LUFS = -120.0
# The two stages of the K-weighting filter at 48 kHz, from the standard: the head's
# acoustic effect, then a high-pass.
_SHELF_B = (1.53512485958697, -2.69169618940638, 1.19839281085285)
_SHELF_A = (1.0, -1.69065929318241, 0.73248077421585)
_HIGHPASS_B = (1.0, -2.0, 1.0)
_HIGHPASS_A = (1.0, -1.99004745483398, 0.99007225036621)


def k_weighted_power(samples: Samples) -> npt.NDArray[np.float64]:
    """Return the K-weighted power of each frame, summed over channels."""
    frames = samples.reshape(len(samples), -1).astype(np.float64)
    shelved = lfilter(_SHELF_B, _SHELF_A, frames, axis=0)
    weighted = lfilter(_HIGHPASS_B, _HIGHPASS_A, shelved, axis=0)
    return np.sum(np.square(weighted), axis=1)


def integrated_loudness(samples: Samples) -> float:
    """Loudness of a whole programme, ignoring its silences (the standard's gating)."""
    blocks = _block_powers(k_weighted_power(samples), window_s=0.4, step_s=0.1)
    audible = blocks[_to_lufs(blocks) > -70.0]
    if not len(audible):
        return _SILENCE_LUFS
    gate = _to_lufs(np.mean(audible)) - 10.0
    return float(_to_lufs(np.mean(audible[_to_lufs(audible) > gate])))


def peak_loudness(samples: Samples) -> float:
    """Loudness of the loudest moment.

    The standard's short-term window is 3 s. A knock on a door is over in half a second, so
    3 s would mostly measure the silence after it and make short sounds far too loud. The
    window therefore shrinks to the time the sound is actually there, but not below 0.4 s.
    """
    power = k_weighted_power(samples)
    window_s = float(np.clip(_active_seconds(power), 0.4, 3.0))
    return float(_to_lufs(np.max(_block_powers(power, window_s=window_s, step_s=0.05))))


def _active_seconds(power: npt.NDArray[np.float64]) -> float:
    """How long the sound stays within 20 dB of its loudest 50 ms."""
    blocks = _block_powers(power, window_s=0.05, step_s=0.05)
    return 0.05 * float(np.count_nonzero(blocks > np.max(blocks) * 0.01))


def _block_powers(
    power: npt.NDArray[np.float64], *, window_s: float, step_s: float
) -> npt.NDArray[np.float64]:
    window = max(1, round(window_s * RATE))
    if len(power) < window:
        return np.array([np.sum(power) / window])
    total = np.concatenate(([0.0], np.cumsum(power)))
    starts = np.arange(0, len(power) - window + 1, max(1, round(step_s * RATE)))
    powers: npt.NDArray[np.float64] = total[starts + window] - total[starts]
    return np.maximum(powers, 0.0) / float(window)


def _to_lufs(power: npt.ArrayLike) -> npt.NDArray[np.float64]:
    return -0.691 + 10.0 * np.log10(np.maximum(np.asarray(power, dtype=np.float64), 1e-12))
