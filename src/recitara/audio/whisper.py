"""Takes the voice out of speech and leaves the breath.

``whisper`` is not used when a book is rendered: listeners would understand every word, but
quality predictors place the result near a formant synthesiser. ``effects`` speaks softly
instead. It stays here for engines and voices that take it better.
"""

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

from recitara.audio.levels import Floats
from recitara.audio.pitch import track_pitch
from recitara.audio.spectrum import HOP_S, frame_sizes, noise_like, outline, spectra
from recitara.audio.tone import high_pass
from recitara.domain.clip import AudioClip, Samples

_VOWEL_DROP_DB = -9.0
"""Whispered vowels lose far more energy than consonants, which hardly change."""
_FIRST_FORMANT_LIFT = 1.06


def whisper(clip: AudioClip, *, seed: int = 0) -> AudioClip:
    """Return ``clip`` whispered: the same words, no vocal folds.

    Voiced sounds are replaced by noise that passes through the same mouth (the spectral
    outline is kept, so the words are too); voiceless consonants stay as they were spoken.
    """
    rate = clip.sample_rate
    if len(clip.samples) == 0:
        return clip
    voiced = _voicing(clip)
    samples = high_pass(clip.samples, rate, 150.0)
    frames = spectra(samples, rate)
    shape = outline(frames, rate)
    hz = np.asarray(np.fft.rfftfreq(frame_sizes(rate)[2], 1 / rate), dtype=np.float64)
    breathy = _lifted(shape, _FIRST_FORMANT_LIFT) * _whisper_tilt(hz)
    noise = noise_like(breathy * voiced[:, None], rate, len(samples), seed)
    unvoiced = np.interp(np.arange(len(samples)) / rate, np.arange(len(voiced)) * HOP_S, 1 - voiced)
    mixed = np.asarray(samples * unvoiced + noise, dtype=np.float32)
    return AudioClip(high_pass(mixed, rate, 180.0), rate)


def breath_noise(samples: Samples, sample_rate: int, seed: int) -> Samples:
    """Return the breath that leaks through a voice: its outline, above the first formant."""
    noise = noise_like(
        outline(spectra(samples, sample_rate), sample_rate), sample_rate, len(samples), seed
    )
    return high_pass(noise, sample_rate, 1500.0, order=1)


def _voicing(clip: AudioClip) -> Floats:
    """Return 0..1 per hop; slightly generous, because a leftover buzz gives it away."""
    track = track_pitch(clip.samples, clip.sample_rate)
    count = len(clip.samples) // frame_sizes(clip.sample_rate)[1] + 1
    hard = np.array([track.at(i * HOP_S) > 0 for i in range(count)], dtype=np.float64)
    return np.asarray(uniform_filter1d(maximum_filter1d(hard, 7), 3))


def _lifted(shape: Floats, factor: float) -> Floats:
    bins = np.arange(shape.shape[1])
    return np.stack([np.interp(bins / factor, bins, row) for row in shape])


def _whisper_tilt(hz: Floats) -> Floats:
    """Undo the falling spectrum of the vocal folds: less chest, more air."""
    rise_db = 4.5 * np.log2(np.clip(hz, 100, 4000) / 1000)
    return np.asarray(10 ** ((_VOWEL_DROP_DB + rise_db) / 20))
