"""A voice made of arithmetic: known pitch, known formants, known pauses."""

import numpy as np
from scipy.signal import lfilter

from recitara.domain.clip import AudioClip

RATE = 48_000


def vowel(seconds: float, hz: float, formants: tuple[float, ...] = (700, 1220, 2600)) -> AudioClip:
    """A steady vowel with a little natural vibrato."""
    count = round(seconds * RATE)
    melody = hz * (1 + 0.02 * np.sin(2 * np.pi * 3 * np.arange(count) / RATE))
    phase = np.cumsum(melody / RATE)
    pulses = np.diff(np.floor(phase), prepend=0.0)
    sound = lfilter([1.0], [1.0, -0.97], pulses)
    for formant in formants:
        radius = np.exp(-np.pi * 90 / RATE)
        angle = 2 * np.pi * formant / RATE
        sound = lfilter([1 - radius], [1, -2 * radius * np.cos(angle), radius**2], sound)
    sound = sound - sound.mean()
    edge = np.clip(np.minimum(np.arange(count), count - np.arange(count)) / (0.02 * RATE), 0, 1)
    return AudioClip((sound / np.abs(sound).max() * 0.5 * edge).astype(np.float32), RATE)


def hiss(seconds: float, level: float, seed: int = 1) -> np.ndarray:
    """A voiceless consonant."""
    noise = np.random.default_rng(seed).standard_normal(round(seconds * RATE)) * level
    return lfilter([1, -0.9], [1.0], noise).astype(np.float32)


def silence(seconds: float) -> np.ndarray:
    return np.zeros(round(seconds * RATE), dtype=np.float32)


def phrases(*seconds: float, pause: float = 0.3, hz: float = 130.0) -> AudioClip:
    """Several vowels with pauses in between."""
    parts: list[np.ndarray] = []
    for length in seconds:
        parts += [vowel(length, hz).samples, silence(pause)]
    return AudioClip(np.concatenate(parts[:-1]), RATE)


def formant_shift_semitones(before: AudioClip, after: AudioClip) -> float:
    """How far the spectral outline moved, whatever the pitch did."""
    from recitara.audio.spectrum import outline, spectra

    def shape(clip: AudioClip) -> np.ndarray:
        rows = outline(spectra(clip.samples, clip.sample_rate), clip.sample_rate)
        return np.log(rows[len(rows) // 4 : -len(rows) // 4]).mean(axis=0)

    grid = np.geomspace(350, 5000, 800)
    semitone = 12 * np.log2(grid[1] / grid[0])
    bins = np.arange(len(shape(before))) * RATE / 2 / (len(shape(before)) - 1)
    first, second = (np.diff(np.interp(grid, bins, shape(c))) for c in (before, after))
    reach = round(7 / semitone)

    def likeness(shift: int) -> float:
        a = first[max(0, -shift) : len(first) - max(0, shift)]
        b = second[max(0, shift) : len(second) - max(0, -shift)]
        return float(np.corrcoef(a, b)[0, 1])

    return max(range(-reach, reach + 1), key=likeness) * semitone
