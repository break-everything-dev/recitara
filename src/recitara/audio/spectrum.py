"""Short-time spectra: the smooth outline of a voice, and noise in that outline."""

import numpy as np
import numpy.typing as npt

from recitara.audio.levels import Floats
from recitara.domain.clip import Samples

HOP_S = 0.00625
"""Four hops make a window of 25 ms: short enough for consonants, long enough for a voice."""
_ENVELOPE_DETAIL_S = 0.0016
"""Cepstral cut-off. Shorter than any period of a voice, so harmonics are smoothed away."""
_ENVELOPE_PASSES = 4


def frame_sizes(sample_rate: int) -> tuple[int, int, int]:
    """Return window, hop and transform length in samples."""
    hop = round(HOP_S * sample_rate)
    window = 4 * hop
    return window, hop, 1 << (window - 1).bit_length()


def spectra(samples: Samples, sample_rate: int) -> npt.NDArray[np.complex128]:
    """Return one spectrum per hop, shape ``(frames, bins)``."""
    window, hop, size = frame_sizes(sample_rate)
    count = len(samples) // hop + 1
    padded = np.pad(samples.astype(np.float64), (window // 2, window))
    frames = np.lib.stride_tricks.sliding_window_view(padded, window)[: count * hop : hop]
    return np.asarray(np.fft.rfft(frames * _hann(window), size, axis=1))


def overlap_add(frames: npt.NDArray[np.complex128], sample_rate: int, length: int) -> Samples:
    """Turn spectra back into ``length`` samples of sound."""
    window, hop, size = frame_sizes(sample_rate)
    pieces = np.fft.irfft(frames, size, axis=1)[:, :window] * _hann(window)
    out = np.zeros((len(frames) - 1) * hop + window)
    for index, piece in enumerate(pieces):
        out[index * hop : index * hop + window] += piece
    # Four overlapping squared Hann windows add up to 1.5 everywhere.
    out = np.pad(out / 1.5, (0, max(0, window // 2 + length - len(out))))
    return np.asarray(out[window // 2 : window // 2 + length], dtype=np.float32)


def outline(frames: npt.NDArray[np.complex128], sample_rate: int) -> Floats:
    """Return the smooth magnitude envelope of each spectrum, resting on its peaks."""
    log = np.log(np.abs(frames) + 1e-9)
    size = 2 * (frames.shape[1] - 1)
    keep = round(_ENVELOPE_DETAIL_S * sample_rate)
    lifter = np.zeros(size)
    lifter[: keep + 1] = 0.5 + 0.5 * np.cos(np.pi * np.arange(keep + 1) / (keep + 1))
    lifter[-keep:] = lifter[keep:0:-1]
    target = smooth = log
    for _ in range(_ENVELOPE_PASSES):
        smooth = np.fft.rfft(np.fft.irfft(target, size, axis=1) * lifter, axis=1).real
        target = np.maximum(log, smooth)
    return np.asarray(np.exp(smooth))


def noise_like(shape: Floats, sample_rate: int, length: int, seed: int) -> Samples:
    """Return noise whose spectrum follows ``shape``, one row per hop."""
    window, _, _ = frame_sizes(sample_rate)
    noise = np.random.default_rng(seed).standard_normal(length).astype(np.float32)
    level = np.sqrt(np.sum(_hann(window) ** 2))
    return overlap_add(
        spectra(noise, sample_rate)[: len(shape)] / level * shape, sample_rate, length
    )


def _hann(window: int) -> Floats:
    return np.asarray(0.5 - 0.5 * np.cos(2 * np.pi * np.arange(window) / window))
