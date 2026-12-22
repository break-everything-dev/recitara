"""The acoustics of a place, made from scratch.

Each room is a stereo impulse response: a few early reflections, then noise that dies away,
the treble first. It is meant to be felt rather than noticed.
"""

import zlib
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy.signal import fftconvolve

from recitara.audio.levels import from_db
from recitara.audio.loudness import integrated_loudness
from recitara.audio.spectrum import HOP_S, frame_sizes, noise_like
from recitara.audio.tone import high_pass
from recitara.domain.clip import AudioClip, Samples
from recitara.domain.script import Room


@dataclass(frozen=True, slots=True)
class _Acoustics:
    decay_s: float
    """Time for the middle register to fall by 60 dB."""
    first_reflection_s: float
    reflections: int
    treble: float
    """Share of the decay time that is left at 8 kHz."""
    diffuse: float
    """Level of the noisy tail relative to the reflections."""
    wet_db: float
    """Loudness of the room relative to the voice."""


_ROOMS = {
    Room.SMALL_ROOM: _Acoustics(0.35, 0.004, 9, 0.6, 0.8, -21.0),
    Room.LARGE_ROOM: _Acoustics(0.7, 0.009, 10, 0.55, 0.9, -20.0),
    Room.HALL: _Acoustics(1.5, 0.017, 10, 0.45, 1.0, -19.5),
    Room.CHURCH: _Acoustics(3.0, 0.026, 8, 0.35, 1.2, -20.0),
    Room.CAVE: _Acoustics(2.2, 0.021, 14, 0.25, 0.8, -18.5),
    Room.OUTDOORS: _Acoustics(0.3, 0.045, 3, 0.3, 0.25, -25.0),
}


def reverberate(clip: AudioClip, room: Room) -> AudioClip | None:
    """Return what the walls add to a mono ``clip``: stereo, longer, without the voice itself.

    ``None`` if the room has no sound of its own.
    """
    acoustics = _ROOMS.get(room)
    if acoustics is None or len(clip.samples) == 0:
        return None
    response = _impulse_response(room, clip.sample_rate)
    source = clip.samples.astype(np.float64)
    wet = np.stack([fftconvolve(source, response[:, side]) for side in (0, 1)], axis=1)
    samples = np.asarray(wet, dtype=np.float32)
    # The clip counts as heard from both loudspeakers, hence the 3 dB.
    voice = integrated_loudness(clip.samples, clip.sample_rate) + 3.01
    echo = integrated_loudness(samples, clip.sample_rate)
    if not np.isfinite(voice) or not np.isfinite(echo):
        return None
    samples *= from_db(voice + acoustics.wet_db - echo)
    return AudioClip(samples, clip.sample_rate)


@lru_cache(maxsize=16)
def _impulse_response(room: Room, sample_rate: int) -> Samples:
    acoustics = _ROOMS[room]
    seed = zlib.crc32(room.value.encode())
    length = round((acoustics.first_reflection_s + acoustics.decay_s) * sample_rate)
    sides = [_one_side(acoustics, sample_rate, length, seed + side) for side in (0, 1)]
    return np.stack(sides, axis=1)


def _one_side(acoustics: _Acoustics, sample_rate: int, length: int, seed: int) -> Samples:
    """Each ear gets its own reflections, which is what makes the room wide."""
    random = np.random.default_rng(seed)
    _, hop, size = frame_sizes(sample_rate)
    frames = length // hop + 1
    hz = np.fft.rfftfreq(size, 1 / sample_rate)
    treble = np.interp(np.log2(hz + 1), np.log2([1, 1000, 8000, 24000]), [0, 0, 1, 1.3])
    decay = acoustics.decay_s * acoustics.treble**treble
    at = np.arange(frames)[:, None] * HOP_S
    shape = 10 ** (-3 * at / decay[None, :]) * (hz[None, :] < 14_000)
    tail = noise_like(shape, sample_rate, length, seed)
    first = round(acoustics.first_reflection_s * sample_rate)
    tail[:first] = 0
    out = tail * acoustics.diffuse / (np.sqrt(np.sum(tail**2)) + 1e-12)

    spacing = random.uniform(0.6, 1.7, acoustics.reflections)
    arrivals = acoustics.first_reflection_s * np.cumsum(spacing) * 1.2
    strength = np.geomspace(1.0, 0.25, acoustics.reflections) * random.uniform(
        0.6, 1.0, acoustics.reflections
    )
    strength /= np.sqrt(np.sum(strength**2))
    for arrival, level in zip(arrivals, strength, strict=True):
        place = round(arrival * sample_rate)
        if place < length:
            # Walls are never flat mirrors: smear each reflection over half a millisecond.
            width = round(0.0005 * sample_rate)
            end = min(length, place + width)
            sign = float(random.choice([-1.0, 1.0]))
            out[place:end] += sign * level * np.hanning(width + 2)[1:-1][: end - place] / 3
    return high_pass(np.asarray(out, dtype=np.float32), sample_rate, 120.0)
