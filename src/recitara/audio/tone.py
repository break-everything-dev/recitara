"""Filters and fades that shape the colour of a recording."""

import math
from typing import Literal

import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt

from recitara.domain.clip import Samples

_RUMBLE_HZ = 40.0
"""Below the deepest voices, some of which go down to 65 Hz at the end of a sentence."""


def high_pass(
    samples: Samples, sample_rate: int, hz: float = _RUMBLE_HZ, *, order: int = 2
) -> Samples:
    """Remove everything below ``hz``, DC included, without shifting the waveform."""
    return _zero_phase(samples, sample_rate, hz, "highpass", order)


def low_pass(samples: Samples, sample_rate: int, hz: float, *, order: int = 2) -> Samples:
    """Remove everything above ``hz``."""
    return _zero_phase(samples, sample_rate, hz, "lowpass", order)


def shelf(
    samples: Samples, sample_rate: int, hz: float, gain_db: float, side: Literal["low", "high"]
) -> Samples:
    """Raise or lower everything below or above ``hz`` by ``gain_db``."""
    if gain_db == 0.0 or len(samples) == 0:
        return samples
    amplitude = 10 ** (gain_db / 40)
    omega = 2 * math.pi * hz / sample_rate
    # Audio EQ Cookbook (R. Bristow-Johnson), shelf slope 0.7. The low shelf is the high
    # shelf with the sign of the cosine turned round.
    cosine = math.cos(omega) if side == "high" else -math.cos(omega)
    slope = math.sin(omega) / 2 * math.sqrt((amplitude + 1 / amplitude) * (1 / 0.7 - 1) + 2)
    sign = 1 if side == "high" else -1
    wide = 2 * math.sqrt(amplitude) * slope
    b = [
        amplitude * ((amplitude + 1) + (amplitude - 1) * cosine + wide),
        -2 * sign * amplitude * ((amplitude - 1) + (amplitude + 1) * cosine),
        amplitude * ((amplitude + 1) + (amplitude - 1) * cosine - wide),
    ]
    a = [
        (amplitude + 1) - (amplitude - 1) * cosine + wide,
        2 * sign * ((amplitude - 1) - (amplitude + 1) * cosine),
        (amplitude + 1) - (amplitude - 1) * cosine - wide,
    ]
    sos = np.array([[*b, *a]]) / a[0]
    return np.asarray(sosfilt(sos, samples, axis=0), dtype=np.float32)


def fade_edges(
    samples: Samples, sample_rate: int, *, fade_in_s: float, fade_out_s: float
) -> Samples:
    """Ease in and out, so that a cut never clicks."""
    out = samples.copy()
    for seconds, part in ((fade_in_s, slice(None)), (fade_out_s, slice(None, None, -1))):
        count = min(len(out), round(seconds * sample_rate))
        ramp = 0.5 - 0.5 * np.cos(np.pi * (np.arange(count) + 0.5) / max(count, 1))
        edge = out[part][:count]
        edge *= (ramp if out.ndim == 1 else ramp[:, None]).astype(np.float32)
    return out


def _zero_phase(
    samples: Samples, sample_rate: int, hz: float, kind: Literal["lowpass", "highpass"], order: int
) -> Samples:
    if len(samples) < 2 or hz >= sample_rate / 2:
        return samples
    sos = butter(order, hz, kind, fs=sample_rate, output="sos")
    padding = min(len(samples) - 1, round(3 * sample_rate / hz))
    out = sosfiltfilt(sos, samples.astype(np.float64), axis=0, padlen=padding)
    return np.asarray(out, dtype=np.float32)
