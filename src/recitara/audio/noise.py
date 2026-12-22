"""Quiet, unobtrusive noises we make ourselves: breath and the air of a room."""

import numpy as np
import numpy.typing as npt

from recitara.audio.levels import Floats, from_db
from recitara.audio.spectrum import frame_sizes, noise_like
from recitara.domain.clip import AudioClip, Samples

ROOM_TONE_DBFS = -65.0
_ROOM_TONE_LOOP_S = 11.0

_INHALE = (
    (350.0, -14.0),
    (1000.0, -5.0),
    (1900.0, 0.0),
    (3600.0, -3.0),
    (7000.0, -14.0),
    (14000.0, -34.0),
)
_EXHALE = (
    (250.0, -12.0),
    (700.0, 0.0),
    (1500.0, -4.0),
    (3000.0, -13.0),
    (6000.0, -24.0),
    (14000.0, -44.0),
)


def breath(
    sample_rate: int, duration_s: float, *, inwards: bool, voice: Floats | None, seed: int
) -> Samples:
    """Return one breath with an RMS level of 1 at its loudest, to be scaled by the caller.

    ``voice`` is the average spectral outline of the speaker (see ``spectrum.outline``);
    it gives the breath the resonances of the throat it is supposed to come from.
    """
    length = round(duration_s * sample_rate)
    _, hop, size = frame_sizes(sample_rate)
    hz = np.fft.rfftfreq(size, 1 / sample_rate)
    points = np.array(_INHALE if inwards else _EXHALE)
    shape = 10 ** (np.interp(np.log(hz + 1), np.log(points[:, 0] + 1), points[:, 1]) / 20)
    if voice is not None:
        # Only the resonances, not the overall tilt, which belongs to the vocal folds.
        resonances = voice / np.maximum(np.convolve(voice, _wide(len(voice)), "same"), 1e-9)
        shape = shape * np.clip(resonances, 0.3, 3.0) ** 0.6
    frames = np.tile(shape, (length // hop + 1, 1))
    sound = noise_like(frames, sample_rate, length, seed)
    steady = float(np.sqrt(np.mean(sound.astype(np.float64) ** 2)))
    return np.asarray(sound / steady * _swell(length, inwards, seed), dtype=np.float32)


def room_tone(sample_rate: int, *, seed: int) -> AudioClip:
    """Return a loop of barely audible air, so that pauses are never digitally empty."""
    overlap = round(0.5 * sample_rate)
    length = round(_ROOM_TONE_LOOP_S * sample_rate) + overlap
    _, hop, size = frame_sizes(sample_rate)
    hz = np.fft.rfftfreq(size, 1 / sample_rate)
    shape = 1.0 / np.sqrt(1.0 + (hz / 250.0) ** 2) * (hz > 30)
    sound = noise_like(np.tile(shape, (length // hop + 1, 1)), sample_rate, length, seed)
    looped = crossfade_loop(sound, overlap)
    level = float(np.sqrt(np.mean(looped.astype(np.float64) ** 2)))
    return AudioClip(
        np.asarray(looped / level * from_db(ROOM_TONE_DBFS), dtype=np.float32), sample_rate
    )


def crossfade_loop(samples: Samples, overlap: int) -> Samples:
    """Blend the last ``overlap`` samples into the first, so the end meets the start."""
    ramp = np.sin(0.5 * np.pi * (np.arange(overlap) + 0.5) / overlap).astype(np.float32)
    if samples.ndim == 2:
        ramp = ramp[:, None]
    body = samples[: len(samples) - overlap].copy()
    body[:overlap] = body[:overlap] * ramp + samples[len(samples) - overlap :] * ramp[::-1]
    return body


def _wide(bins: int) -> npt.NDArray[np.float64]:
    width = max(3, bins // 12)
    return np.ones(width) / width


def _swell(length: int, inwards: bool, seed: int) -> Floats:
    """Loudness over time: air drawn in grows and stops, air let go starts and fades."""
    at = np.linspace(0, 1, length)
    peak = 0.65 if inwards else 0.25
    shape = np.where(
        at < peak, np.sin(0.5 * np.pi * at / peak), np.cos(0.5 * np.pi * (at - peak) / (1 - peak))
    )
    random = np.random.default_rng(seed + 1)
    flutter = np.interp(at, np.linspace(0, 1, 12), random.uniform(0.75, 1.0, 12))
    return np.asarray(np.maximum(shape, 0) ** 1.3 * flutter)
