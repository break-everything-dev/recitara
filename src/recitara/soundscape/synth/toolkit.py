"""Building blocks for synthetic sound.

Time runs in a circle here. Noise is made from random spectra, control curves are periodic
and events that run past the end carry on at the start. A bed built this way has no seam to
hide: the last sample is followed by the first as naturally as any two neighbours.

Nature is irregular at every time scale at once. ``drift`` gives curves with that quality,
and ``texture`` does the same for loudness across time *and* pitch. Most of the difference
between "wind" and "filtered noise" lies in those two functions.
"""

from collections.abc import Callable, Iterable

import numpy as np
import numpy.typing as npt
from scipy.ndimage import gaussian_filter, map_coordinates

from recitara.audio.resample import WORKING_RATE as RATE
from recitara.domain.clip import Samples

Curve = npt.NDArray[np.float64]
Rng = np.random.Generator

HOP = 512
"""Frames of ``sculpt`` and ``texture`` are this many samples apart."""


def bed_length(seconds: float) -> int:
    """Return a number of samples that suits both the frame grid and fast transforms."""
    return round(seconds * RATE / (HOP * 8)) * HOP * 8


def noise(
    rng: Rng, length: int, shape: Callable[[Curve], Curve], *, togetherness: float = 0.35
) -> Samples:
    """Stereo noise of unit level whose spectrum follows ``shape(hertz)``.

    ``togetherness`` is how much the two ears hear the same thing in the bass. It fades
    towards the treble, as it does in a real sound field.
    """
    hertz = np.fft.rfftfreq(length, 1 / RATE)
    gains = shape(np.maximum(hertz, 1.0))
    shared = togetherness / np.sqrt(1 + (hertz / 800) ** 2)
    draws = rng.standard_normal((3, 2, len(hertz)))
    middle, left, right = draws[:, 0] + 1j * draws[:, 1]
    channels = [
        np.fft.irfft(gains * (np.sqrt(shared) * middle + np.sqrt(1 - shared) * own), length)
        for own in (left, right)
    ]
    return unit(np.stack(channels, axis=1))


def unit(samples: npt.NDArray[np.floating]) -> Samples:
    """Scale to a level (RMS) of one."""
    level = float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))
    return (samples / max(level, 1e-12)).astype(np.float32)


def slope(decibels_per_octave: float, *, above: float = 1.0) -> Callable[[Curve], Curve]:
    """Spectrum that is flat up to ``above`` hertz and then falls (or rises)."""
    power = decibels_per_octave / 6.0206
    return lambda hertz: np.maximum(hertz / above, 1.0) ** power


def band(centre: float, octaves: float) -> Callable[[Curve], Curve]:
    """Bell-shaped band, ``octaves`` wide at half its height."""
    return lambda hertz: np.exp(-2.77 * (np.log2(hertz / centre) / octaves) ** 2)


def drift(rng: Rng, length: int, period_s: float, *, roughness: float = 0.5) -> Curve:
    """Random curve through one full circle of ``length`` samples: mean 0, spread 1."""
    return stretched(sketch(rng, length / RATE, period_s, roughness=roughness), length)


def sketch(rng: Rng, seconds: float, period_s: float, *, roughness: float = 0.5) -> Curve:
    """Return a ``drift`` as a coarse curve of 25 points per second.

    Its slowest movement takes about ``period_s``. Each octave faster is ``roughness``
    times as strong, down to about a tenth of a second.
    """
    cycles = max(2, round(seconds / period_s))
    points = max(64, int(seconds * 25))
    curve = np.zeros(points)
    strength = 1.0
    while cycles < points // 3 and strength > 0.02:
        spectrum = np.zeros(points // 2 + 1, complex)
        lowest, highest = max(1, cycles // 2), cycles + 1
        count = highest - lowest
        spectrum[lowest:highest] = rng.standard_normal(count) + 1j * rng.standard_normal(count)
        layer = np.fft.irfft(spectrum, points)
        curve += strength * layer / max(float(layer.std()), 1e-12)
        strength *= roughness
        cycles *= 2
    return np.asarray((curve - curve.mean()) / max(float(curve.std()), 1e-12))


def stretched(curve: Curve, length: int) -> Curve:
    """Resample a periodic curve smoothly (cubic) to ``length`` points."""
    positions = np.arange(length) * len(curve) / length
    return np.asarray(map_coordinates(curve, positions[None], order=3, mode="grid-wrap"))


def upsampled(samples: Curve, length: int) -> Curve:
    """Bring a periodic sound made at a lower rate up to ``length`` samples."""
    narrow = np.fft.rfft(samples)
    spectrum = np.zeros(length // 2 + 1, complex)
    spectrum[: len(narrow) - 1] = narrow[:-1]
    return np.asarray(np.fft.irfft(spectrum, length) * length / len(samples))


def frames_of(curve: Curve) -> Curve:
    """Read a sample-rate curve at the frames of ``sculpt``; shaped to broadcast over bins."""
    return curve[::HOP, None]


def frame_hertz(window: int) -> Curve:
    """Centre frequency of each bin of ``sculpt``."""
    return np.asarray(np.maximum(np.fft.rfftfreq(window, 1 / RATE), RATE / window / 2))


def texture(
    rng: Rng, length: int, window: int, *, seconds: float, octaves: float, depth_db: float
) -> Curve:
    """Random gains over time and pitch, so that no two bands of a noise move together."""
    frames = length // HOP
    rows = 48
    field = rng.standard_normal((frames, rows))
    spread = (seconds * RATE / HOP / 2, octaves * rows / 20)
    field = gaussian_filter(field, spread, mode=("wrap", "nearest"))
    field *= depth_db / max(float(field.std()), 1e-12)
    # Ten octaves up from 20 Hz, spread over the rows.
    position = np.clip(np.log2(frame_hertz(window) / 20) / 10 * (rows - 1), 0, rows - 1.001)
    lower = position.astype(int)
    share = position - lower
    decibels = field[:, lower] * (1 - share) + field[:, lower + 1] * share
    return np.asarray(10 ** (decibels / 20))


def sculpt(source: Samples, gains: Curve, *, window: int = 2048) -> Samples:
    """Filter ``source`` with a response that changes from frame to frame.

    ``gains`` has one row per ``HOP`` samples and one column per bin of ``window``.
    """
    length = len(source)
    # Root-Hann going in and coming out: together they add up to a constant, and the second
    # one hides the edges of a frame whose filter rings longer than the frame.
    taper = np.sqrt(np.hanning(window + 1)[:-1]).astype(np.float32)
    level = 2.0 * HOP / window
    result = np.zeros_like(source)
    frames = length // HOP
    offsets = np.arange(window) - window // 2
    for first in range(0, frames, 256):
        rows = np.arange(first, min(first + 256, frames))
        index = (rows[:, None] * HOP + offsets) % length
        spectra = np.fft.rfft(source[index] * taper[None, :, None], axis=1)
        shaped = np.fft.irfft(spectra * gains[rows, :, None], window, axis=1)
        shaped *= taper[None, :, None] * level
        for row, piece in zip(index, shaped, strict=True):
            result[row] += piece.astype(np.float32)
    return result


def ring(
    rng: Rng, hertz: npt.ArrayLike, decay_s: npt.ArrayLike, gain: npt.ArrayLike, seconds: float
) -> Curve:
    """Struck body: a sum of sines that die away, each with its own pitch and decay."""
    pitch, decay, level = np.broadcast_arrays(
        np.atleast_1d(hertz), np.atleast_1d(decay_s), np.atleast_1d(gain)
    )
    time = np.arange(max(1, round(seconds * RATE))) / RATE
    phases = rng.uniform(0, 2 * np.pi, len(pitch))
    waves = np.sin(2 * np.pi * pitch[:, None] * time + phases[:, None])
    return np.asarray((level[:, None] * np.exp(-time / decay[:, None]) * waves).sum(axis=0))


def burst(rng: Rng, seconds: float, *, attack_s: float = 0.0005) -> Curve:
    """Short crack of noise that dies away within ``seconds``."""
    time = np.arange(max(2, round(seconds * RATE))) / RATE
    envelope = np.minimum(time / attack_s, 1.0) * np.exp(-time / (seconds / 5))
    return np.asarray(rng.standard_normal(len(time)) * envelope)


def random_times(rng: Rng, length: int, per_second: float, density: Curve | None = None) -> Curve:
    """Moments (in samples) of independent events, more of them where ``density`` is high."""
    count = int(rng.poisson(per_second * length / RATE))
    if density is None:
        return np.sort(rng.uniform(0, length, count))
    grid = np.concatenate(([0.0], np.cumsum(np.maximum(density[::HOP], 0.0))))
    chosen = rng.uniform(0, grid[-1], count)
    return np.asarray(np.sort(np.interp(chosen, grid, np.arange(len(grid)) * float(HOP))))


def place(canvas: Samples, grains: Iterable[tuple[float, Curve, float]]) -> None:
    """Add mono grains ``(moment, samples, pan)`` to a stereo circle, in place.

    ``pan`` runs from -1 (left) to 1 (right). The far ear also hears it a little later.
    """
    length = len(canvas)
    for moment, samples, pan in grains:
        angle = (np.clip(pan, -1, 1) + 1) * np.pi / 4
        for channel, level, side in ((0, np.cos(angle), -1), (1, np.sin(angle), 1)):
            delay = max(0.0, -pan * side) * 0.0006 * RATE
            start = int(moment + delay) % length
            piece = (samples * level).astype(np.float32)[:length]
            head = min(len(piece), length - start)
            canvas[start : start + head, channel] += piece[:head]
            canvas[: len(piece) - head, channel] += piece[head:]


def in_room(
    rng: Rng, dry: Samples, *, seconds: float, wet: float, damping_hz: float = 3000.0
) -> Samples:
    """Put a sound in a room: early reflections, then a tail whose treble dies first.

    The tail wraps around the circle. One-off sounds need silence at the end to hold it.
    """
    size = min(len(dry), round(seconds * 1.2 * RATE))
    time = np.arange(size) / RATE
    hertz = np.fft.rfftfreq(len(dry), 1 / RATE)
    wetness = np.zeros_like(dry)
    for channel in range(2):
        tail = rng.standard_normal(size)
        treble = tail * np.exp(-time * 6.9 / (seconds * 0.35))
        bass = tail * np.exp(-time * 6.9 / seconds)
        split = 1 / np.sqrt(1 + (hertz / damping_hz) ** 4)
        response = np.fft.rfft(bass, len(dry)) * split
        response += np.fft.rfft(treble, len(dry)) * (1 - split)
        for arrival in rng.uniform(0.004, 0.03 + seconds * 0.02, 6):
            response += np.exp(-2j * np.pi * hertz * arrival) * rng.choice((-6.0, 6.0))
        response *= np.sqrt(hertz**2 / (hertz**2 + 80.0**2))
        wetness[:, channel] = np.fft.irfft(np.fft.rfft(dry[:, channel]) * response, len(dry))
    # Echoes come from all around, so both ears get the same amount however the sound is placed.
    strength = np.sqrt(np.mean(np.square(wetness), axis=0))
    level = float(np.sqrt(np.mean(np.square(dry)))) / np.maximum(strength, 1e-12)
    return np.asarray(dry * (1 - wet) + wetness * level * wet, np.float32)
