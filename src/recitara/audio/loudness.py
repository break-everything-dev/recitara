"""Loudness as people hear it (ITU-R BS.1770-4), and true peak.

The meter takes a recording in blocks, so a chapter of an hour needs no more memory than a
sentence.
"""

import math

import numpy as np
from scipy.signal import firwin, sosfilt, upfirdn

from recitara.audio.levels import Floats
from recitara.domain.clip import Samples

_STEP_S = 0.1
_WINDOW_STEPS = 4
_ABSOLUTE_GATE = -70.0
_RELATIVE_GATE = -10.0
_OFFSET = -0.691

_OVERSAMPLING = 4
_PEAK_TAPS = 12
"""Per phase, as in the reference filter of BS.1770-4, annex 2."""
_PEAK_CHUNK = 4096


class LoudnessMeter:
    """Measures a stream of blocks, mono ``(n,)`` or stereo ``(n, 2)``."""

    def __init__(self, sample_rate: int) -> None:
        self._sections = _k_weighting(sample_rate)
        self._step = round(_STEP_S * sample_rate)
        self._state: Floats | None = None
        self._rest: Floats = np.zeros(0)
        self._powers: list[Floats] = []

    def feed(self, block: Samples) -> None:
        """Take the next block."""
        if len(block) == 0:
            return
        channels = block[:, None] if block.ndim == 1 else block
        if self._state is None:
            self._state = np.zeros((len(self._sections), 2, channels.shape[1]))
        weighted, self._state = sosfilt(
            self._sections, channels.astype(np.float64), axis=0, zi=self._state
        )
        power = np.concatenate([self._rest, np.sum(weighted**2, axis=1)])
        whole = len(power) // self._step * self._step
        self._powers.append(power[:whole].reshape(-1, self._step).mean(axis=1))
        self._rest = power[whole:]

    def momentary(self) -> Floats:
        """Return the loudness of every 400 ms window, one per 100 ms, in LUFS."""
        return _lufs(self._windows())

    def integrated(self) -> float:
        """Return the gated loudness of everything so far, ``-inf`` for silence."""
        windows = self._windows()
        loud = windows[_lufs(windows) > _ABSOLUTE_GATE]
        if len(loud) == 0:
            return -math.inf
        gate = float(_lufs(np.mean(loud, keepdims=True))[0]) + _RELATIVE_GATE
        return float(_lufs(np.mean(loud[_lufs(loud) > gate], keepdims=True))[0])

    def _windows(self) -> Floats:
        steps = np.concatenate([*self._powers, np.zeros(0)])
        if len(steps) < _WINDOW_STEPS:
            # Too short for a single window ("Oh!"): use what there is.
            total = float(steps.sum() * self._step + self._rest.sum())
            length = len(steps) * self._step + len(self._rest)
            return np.array([total / length]) if length else np.zeros(0)
        total_power = np.cumsum(np.concatenate([[0.0], steps]))
        windows = (total_power[_WINDOW_STEPS:] - total_power[:-_WINDOW_STEPS]) / _WINDOW_STEPS
        return np.asarray(windows)


def integrated_loudness(samples: Samples, sample_rate: int) -> float:
    """Return the loudness of a whole recording in LUFS."""
    meter = LoudnessMeter(sample_rate)
    meter.feed(samples)
    return meter.integrated()


def loudest_moment(samples: Samples, sample_rate: int) -> float:
    """Return the loudest 400 ms in LUFS: how loud a bang is, whatever follows it."""
    meter = LoudnessMeter(sample_rate)
    meter.feed(samples)
    return float(np.max(meter.momentary(), initial=-math.inf))


def k_weighted_power(samples: Samples, sample_rate: int) -> Floats:
    """Return the power of every sample as the ear weighs it, all channels together."""
    channels = samples.reshape(len(samples), -1).astype(np.float64)
    return np.asarray(np.sum(sosfilt(_k_weighting(sample_rate), channels, axis=0) ** 2, axis=1))


def event_loudness(samples: Samples, sample_rate: int) -> float:
    """Return how loud a single sound is while it lasts, in LUFS.

    A knock on a door is over in half a second, a passing train in ten. So the window is as
    long as the sound stays within 20 dB of its loudest 50 ms, from 0.4 s up to the 3 s of
    the standard's short-term loudness.
    """
    power = k_weighted_power(samples, sample_rate)
    if not power.any():
        return -math.inf
    short = _window_powers(power, round(0.05 * sample_rate), round(0.05 * sample_rate))
    lasting = 0.05 * float(np.count_nonzero(short > 0.01 * short.max()))
    window = round(min(max(lasting, 0.4), 3.0) * sample_rate)
    return float(_lufs(_window_powers(power, window, round(0.05 * sample_rate))).max())


def _window_powers(power: Floats, window: int, step: int) -> Floats:
    if len(power) < window:
        return np.array([power.sum() / window])
    total = np.concatenate([[0.0], np.cumsum(power)])
    starts = np.arange(0, len(power) - window + 1, step)
    return np.asarray(np.maximum(total[starts + window] - total[starts], 0.0) / window)


class PeakMeter:
    """Finds the highest point of the waveform, between the samples too."""

    def __init__(self) -> None:
        self._tail: Samples | None = None
        self.peak = 0.0

    def feed(self, block: Samples) -> None:
        """Take the next block."""
        if len(block) == 0:
            return
        joined = block if self._tail is None else np.concatenate([self._tail, block])
        self.peak = max(self.peak, float(np.max(oversampled_peaks(joined, above=self.peak))))
        self._tail = joined[-_PEAK_TAPS:]

    @property
    def dbtp(self) -> float:
        """Peak in dB relative to full scale."""
        return 20 * math.log10(max(self.peak, 1e-7))


def true_peak_dbtp(samples: Samples) -> float:
    """Return the true peak of a whole recording."""
    meter = PeakMeter()
    meter.feed(samples)
    return meter.dbtp


def oversampled_peaks(samples: Samples, *, above: float = 0.0) -> Samples:
    """Return, for every sample, the highest magnitude around it in any channel.

    Only peaks higher than ``above`` are of interest: where nothing between the samples
    can reach that, the samples themselves are returned, which saves most of the work.
    """
    channels = samples[:, None] if samples.ndim == 1 else samples
    peaks = np.abs(channels[:, 0])
    for side in range(1, channels.shape[1]):
        peaks = np.maximum(peaks, np.abs(channels[:, side]))
    context = _PEAK_TAPS
    for start in range(0, len(peaks), _PEAK_CHUNK):
        end = min(start + _PEAK_CHUNK, len(peaks))
        first, last = max(0, start - context), min(len(peaks), end + context)
        if float(np.max(peaks[first:last])) * _MOST_OVERSHOOT <= above:
            continue
        dense = upfirdn(_PEAK_FILTER, channels[first:last], up=_OVERSAMPLING, axis=0)
        offset = (len(_PEAK_FILTER) - 1) // 2 + (start - first) * _OVERSAMPLING
        for phase in range(1, _OVERSAMPLING):
            between = dense[offset + phase :: _OVERSAMPLING][: end - start]
            for side in range(channels.shape[1]):
                np.maximum(peaks[start:end], np.abs(between[:, side]), out=peaks[start:end])
    return np.asarray(peaks, dtype=np.float32)


_PEAK_FILTER = np.asarray(
    firwin(_OVERSAMPLING * _PEAK_TAPS + 1, 1 / _OVERSAMPLING, window=("kaiser", 6.0))
    * _OVERSAMPLING,
    dtype=np.float32,
)


_MOST_OVERSHOOT = float(
    max(np.abs(_PEAK_FILTER[phase::_OVERSAMPLING]).sum() for phase in range(_OVERSAMPLING))
)
"""No wave can rise further than this between its samples."""


def _lufs(power: Floats) -> Floats:
    return np.asarray(_OFFSET + 10 * np.log10(np.maximum(power, 1e-20)))


def _k_weighting(sample_rate: int) -> Floats:
    """Return the two filters of BS.1770-4 for any sample rate.

    The standard only lists coefficients for 48 kHz; these are the analogue prototypes
    behind them (after De Man, "Evaluation of implementations of the EBU R128 loudness
    measurement", 2018), which reproduce the listed values at 48 kHz.
    """
    gain_db, corner, quality = 3.999843853973347, 1681.974450955533, 0.7071752369554196
    k = math.tan(math.pi * corner / sample_rate)
    high = 10 ** (gain_db / 20)
    middle = high**0.4996667741545416
    norm = 1 + k / quality + k * k
    shelf = [
        (high + middle * k / quality + k * k) / norm,
        2 * (k * k - high) / norm,
        (high - middle * k / quality + k * k) / norm,
        1.0,
        2 * (k * k - 1) / norm,
        (1 - k / quality + k * k) / norm,
    ]
    corner, quality = 38.13547087602444, 0.5003270373238773
    k = math.tan(math.pi * corner / sample_rate)
    norm = 1 + k / quality + k * k
    rumble = [1.0, -2.0, 1.0, 1.0, 2 * (k * k - 1) / norm, (1 - k / quality + k * k) / norm]
    return np.array([shelf, rumble])
