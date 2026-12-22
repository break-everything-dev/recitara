"""Decibels, short-term level and gains that vary over time."""

import numpy as np
import numpy.typing as npt
from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d

from recitara.domain.clip import Samples

Floats = npt.NDArray[np.float64]

LEVEL_STEP_S = 0.005
_SILENT_DB = -120.0


def to_db(amplitude: float) -> float:
    """Return an amplitude as decibels relative to full scale."""
    return float(20 * np.log10(max(amplitude, 1e-6)))


def from_db(decibels: float) -> float:
    """Return decibels as an amplitude factor."""
    return float(10 ** (decibels / 20))


def level_track(samples: Samples, sample_rate: int, *, window_s: float = 0.02) -> Floats:
    """Return the RMS level in dB around every ``LEVEL_STEP_S`` seconds."""
    if len(samples) == 0:
        return np.zeros(0)
    step = max(1, round(LEVEL_STEP_S * sample_rate))
    blocks = -(-len(samples) // step)
    square = np.zeros(blocks * step)
    square[: len(samples)] = np.square(samples.astype(np.float64))
    power = square.reshape(blocks, step).mean(axis=1)
    size = max(1, round(window_s / LEVEL_STEP_S))
    smooth = uniform_filter1d(power, size, mode="constant")
    return np.asarray(10 * np.log10(np.maximum(smooth, 10 ** (_SILENT_DB / 10))))


def apply_gain_track(samples: Samples, sample_rate: int, gain_db: Floats) -> Samples:
    """Apply a gain given every ``LEVEL_STEP_S`` seconds, gliding in between."""
    step = max(1, round(LEVEL_STEP_S * sample_rate))
    centres = (np.arange(len(gain_db)) + 0.5) * step
    gain = np.interp(np.arange(len(samples)), centres, 10 ** (gain_db / 20))
    return np.asarray(samples * gain, dtype=np.float32)


def compress(
    samples: Samples, sample_rate: int, *, ratio: float, threshold_db: float = -12.0
) -> Samples:
    """Even out loud and soft parts, as a voice under effort does by itself.

    ``threshold_db`` is relative to the clip's own loud parts, so the result does not
    depend on how hot the clip was recorded.
    """
    if ratio <= 1.0 or len(samples) == 0:
        return samples
    level = level_track(samples, sample_rate, window_s=0.03)
    knee = float(np.percentile(level, 95)) + threshold_db
    over = np.maximum(level - knee, 0.0)
    gain = -over * (1.0 - 1.0 / ratio)
    # Looking ahead 10 ms and smoothing keeps the gain from distorting the waveform.
    eased = uniform_filter1d(minimum_filter1d(gain, 5), 9)
    return apply_gain_track(samples, sample_rate, eased)


def speech_level_db(samples: Samples, sample_rate: int) -> float:
    """Return the level of the parts where something is being said."""
    level = level_track(samples, sample_rate)
    if len(level) == 0:
        return _SILENT_DB
    busy = level[level > float(level.max()) - 20.0]
    return float(10 * np.log10(np.mean(10 ** (busy / 10))))


def spread_max(values: Floats, seconds: float) -> Floats:
    """Hold every peak for ``seconds`` to either side."""
    return np.asarray(maximum_filter1d(values, 2 * round(seconds / LEVEL_STEP_S) + 1))
