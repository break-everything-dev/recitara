"""Turns raw audio into something a mixer can use blindly.

After this every asset is 48 kHz stereo, free of rumble, equally loud, and either loops
without a seam (beds) or starts and ends softly (events).
"""

from collections.abc import Callable

import numpy as np
import numpy.typing as npt
from scipy.fft import next_fast_len
from scipy.ndimage import gaussian_filter1d, maximum_filter1d

from recitara.audio.loudness import event_loudness, integrated_loudness, k_weighted_power
from recitara.audio.resample import WORKING_RATE as RATE
from recitara.domain.clip import Samples

REFERENCE_LUFS = -23.0
"""Loudness of every prepared asset: integrated for beds, loudest moment for events.

All are the same, so a mixer can treat "5 %" the same for rain and for a church bell.
"""

_CEILING = 0.89  # -1 dBFS: leaves room for the overshoot of lossy encoders
LOW_CUT_HZ = 40.0
"""Below this there is only rumble: wind on the microphone, traffic, footfall on the floor."""
_SPIKE_DB = 3.0  # how far a bed may rise above its own usual peaks
_CONTROL_RATE = 100


def finish_bed(
    loop: Samples, *, low_cut_hz: float = LOW_CUT_HZ, high_cut_hz: float | None = None
) -> Samples:
    """Prepare a stereo loop: no rumble, no startling peaks, reference loudness.

    Every step treats the end as leading back to the start, so a seamless loop stays one.
    """
    return _at_reference(_tame(_filtered(loop, low_cut_hz, high_cut_hz)), integrated_loudness)


def finish_event(
    event: Samples,
    *,
    fade_in_s: float = 0.004,
    fade_out_s: float = 0.15,
    low_cut_hz: float = LOW_CUT_HZ,
    high_cut_hz: float | None = None,
) -> Samples:
    """Prepare a stereo one-off: no rumble, soft edges, reference loudness."""
    padding = np.zeros((RATE // 5, event.shape[1]), np.float32)
    clean = _filtered(np.concatenate((event, padding)), low_cut_hz, high_cut_hz)[: len(event)]
    faded = faded_edges(clean, fade_in_s=fade_in_s, fade_out_s=fade_out_s)
    return _at_reference(faded, event_loudness)


def faded_edges(samples: Samples, *, fade_in_s: float, fade_out_s: float) -> Samples:
    """Fade in and out with raised cosines, sharing the clip if it is very short."""
    result = samples.copy()
    into = min(round(fade_in_s * RATE), len(samples) // 4)
    out = min(round(fade_out_s * RATE), len(samples) // 2)
    result[:into] *= _raised_cosine(into)[:, None]
    result[len(result) - out :] *= _raised_cosine(out)[::-1, None]
    return result


def widened(mono: Samples, *, width: float, seed: int = 0) -> Samples:
    """Spread a mono recording over two channels.

    A short diffuse copy goes in opposite polarity to left and right. Summed back to mono
    it cancels exactly, so nothing changes for a listener with one loudspeaker. The bass
    stays in the middle, where ears expect it.
    """
    rng = np.random.default_rng(seed)
    length = round(0.018 * RATE)
    diffuser = rng.standard_normal(length) * np.exp(-np.arange(length) / (0.005 * RATE))
    size = next_fast_len(len(mono) + length, real=True)
    hertz = np.fft.rfftfreq(size, 1 / RATE)
    treble = np.fft.rfft(mono, size) * (hertz / 250) / np.hypot(1, hertz / 250)
    side = np.fft.irfft(treble * np.fft.rfft(diffuser, size), size)[: len(mono)]
    # Compared with the treble alone; otherwise a rumbling recording would come out too wide.
    side *= width * _rms(np.fft.irfft(treble, size)[: len(mono)]) / max(_rms(side), 1e-9)
    return np.stack((mono + side, mono - side), axis=1).astype(np.float32)


def _filtered(samples: Samples, low_cut_hz: float, high_cut_hz: float | None) -> Samples:
    spectrum = np.fft.rfft(samples, axis=0)
    hertz = np.fft.rfftfreq(len(samples), 1 / RATE)
    ratio = hertz / low_cut_hz
    response = ratio**4 / np.sqrt(1 + ratio**8)
    if high_cut_hz is not None:
        # Gentle, because air and walls are.
        response /= 1 + (hertz / high_cut_hz) ** 2
    return np.fft.irfft(spectrum * response[:, None], len(samples), axis=0).astype(np.float32)


def _tame(loop: Samples) -> Samples:
    """Turn down moments that stick out, so that a quiet bed never makes anyone jump.

    What counts as sticking out? Not the tick of a clock, although it is far louder than the
    pause around it, because it comes every second. So the yardstick is the peak level that
    most stretches of two seconds reach; only what goes well beyond that is turned down.
    """
    hop = RATE // _CONTROL_RATE
    whole = len(loop) // hop * hop
    power = k_weighted_power(loop, RATE)[:whole].reshape(-1, hop).mean(axis=1)
    level = 10 * np.log10(gaussian_filter1d(power, 4, mode="wrap") + 1e-12)
    peaks = maximum_filter1d(level, 2 * _CONTROL_RATE, mode="wrap")
    excess = np.maximum(level - np.percentile(peaks, 75) - _SPIKE_DB, 0.0)
    if not excess.any():
        return loop
    held = gaussian_filter1d(maximum_filter1d(excess, 25, mode="wrap"), 6, mode="wrap")
    times = np.arange(len(loop)) / hop
    curve = np.interp(times, np.arange(len(held)) + 0.5, held, period=len(held))
    return np.asarray(loop * (10 ** (-curve / 20))[:, None], np.float32)


def _at_reference(samples: Samples, loudness: Callable[[Samples, int], float]) -> Samples:
    """Bring to the reference loudness. Rounding off peaks takes a little away, so repeat."""
    for _ in range(3):
        gain_db = min(REFERENCE_LUFS - loudness(samples, RATE), 80.0)
        samples = _limited(samples * np.float32(10 ** (gain_db / 20)))
    return samples


def _limited(samples: Samples) -> Samples:
    """Round off peaks above the ceiling; everything below 70 % of it is untouched."""
    knee = 0.7 * _CEILING
    size = np.abs(samples)
    if size.max(initial=0.0) <= _CEILING:
        return samples.astype(np.float32)
    room = _CEILING - knee
    bent = knee + room * np.tanh((size - knee) / room)
    return np.where(size > knee, np.sign(samples) * bent, samples).astype(np.float32)


def _raised_cosine(length: int) -> npt.NDArray[np.float32]:
    ramp = 0.5 - 0.5 * np.cos(np.pi * (np.arange(length) + 0.5) / max(length, 1))
    return ramp.astype(np.float32)


def _rms(samples: npt.NDArray[np.floating]) -> float:
    return float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))
