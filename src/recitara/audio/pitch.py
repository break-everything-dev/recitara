"""Finds the pitch of a voice, frame by frame.

Normalised autocorrelation gives a few candidates per frame; a shortest path through them
prefers a steady line over octave jumps. Built for one clean, close voice, which is what
speech engines deliver.
"""

from dataclasses import dataclass
from fractions import Fraction

import numpy as np
import numpy.typing as npt
from scipy.signal import butter, sosfiltfilt

from recitara.audio.resample import resample_by
from recitara.domain.clip import Samples

Floats = npt.NDArray[np.float64]

FRAME_STEP_S = 0.005
_ANALYSIS_RATE = 16_000
_LOWEST_HZ = 55.0
_HIGHEST_HZ = 620.0
_TYPICAL_HZ = 140.0
_WINDOW_S = 0.03
_REACH = 2.6
"""How far, as a factor, a voice may stray from its usual pitch."""
_CANDIDATES = 5
_VOICING_THRESHOLD = 0.5
_OCTAVE_BIAS = 0.03
"""Per octave. A signal repeats at every multiple of its period; prefer the shortest."""
_JUMP_COST = 0.45
_VOICING_CHANGE_COST = 0.18
_SILENCE_BELOW = 0.02
"""Frames this much quieter than the loudest one are never voiced."""


@dataclass(frozen=True, slots=True)
class PitchTrack:
    """Fundamental frequency every ``FRAME_STEP_S`` seconds; 0 where there is no voice."""

    hz: Floats

    @property
    def voiced(self) -> npt.NDArray[np.bool_]:
        """Whether each frame is voiced."""
        return self.hz > 0

    @property
    def median_hz(self) -> float:
        """Typical pitch, or 0 for a clip without voice."""
        voiced = self.hz[self.voiced]
        return float(np.median(voiced)) if len(voiced) else 0.0

    @property
    def step_s(self) -> float:
        """Time from one value to the next."""
        return FRAME_STEP_S

    def between(self, start_s: float, end_s: float) -> Floats:
        """Return the pitch of the voiced frames in a stretch of time."""
        part = self.hz[round(start_s / FRAME_STEP_S) : round(end_s / FRAME_STEP_S)]
        return np.asarray(part[part > 0])

    def at(self, time_s: float) -> float:
        """Return the pitch at one moment, 0 if unvoiced."""
        index = min(round(time_s / FRAME_STEP_S), len(self.hz) - 1)
        return float(self.hz[index]) if index >= 0 else 0.0


def track_pitch(samples: Samples, sample_rate: int) -> PitchTrack:
    """Follow the pitch of a mono recording."""
    if len(samples) == 0:
        return PitchTrack(np.zeros(0))
    mono = resample_by(samples, Fraction(_ANALYSIS_RATE, sample_rate)).astype(np.float64)
    if len(mono) > 64:
        mono = sosfiltfilt(
            butter(2, [50, 1800], "bandpass", fs=_ANALYSIS_RATE, output="sos"),
            mono,
            padlen=min(30, len(mono) - 1),
        )
    similarity, loudness = _similarity(mono)
    rough = PitchTrack(_best_path(similarity, loudness, _LOWEST_HZ, _HIGHEST_HZ))
    usual = rough.median_hz
    if not usual:
        return rough
    # Nobody's melody spans four octaves: a second look near the usual pitch removes
    # frames where a strong formant was taken for the voice itself.
    lowest, highest = max(_LOWEST_HZ, usual / _REACH), min(_HIGHEST_HZ, usual * _REACH)
    return PitchTrack(_best_path(similarity, loudness, lowest, highest))


def _similarity(mono: Floats) -> tuple[Floats, Floats]:
    """Return similarity[frame, lag] of the signal with itself, and each frame's level."""
    window = round(_WINDOW_S * _ANALYSIS_RATE)
    longest = round(_ANALYSIS_RATE / _LOWEST_HZ) + 2
    step = round(FRAME_STEP_S * _ANALYSIS_RATE)
    span = window + longest
    # Centre the pair of windows that is compared for an ordinary voice on the frame.
    padded = np.pad(mono, ((window + round(_ANALYSIS_RATE / _TYPICAL_HZ)) // 2, span))
    count = len(mono) // step + 1
    frames = np.lib.stride_tricks.sliding_window_view(padded, span)[: count * step : step]
    size = 1 << (span + window - 1).bit_length()
    reference = np.fft.rfft(frames[:, :window], size)
    product = np.fft.irfft(np.conj(reference) * np.fft.rfft(frames, size), size)[:, :longest]
    energy = np.cumsum(np.pad(frames**2, ((0, 0), (1, 0))), axis=1)
    lagged = energy[:, window : window + longest] - energy[:, :longest]
    first = lagged[:, :1]
    similarity = product / np.sqrt(np.maximum(first * lagged, 1e-14))
    return similarity, np.sqrt(first[:, 0] / window)


def _best_path(similarity: Floats, loudness: Floats, lowest: float, highest: float) -> Floats:
    """Choose one candidate per frame, or none, so that the line is likely and steady."""
    lags = np.arange(int(_ANALYSIS_RATE / highest), int(_ANALYSIS_RATE / lowest) + 1)
    shortest = lags[0]
    before, inner, after = (similarity[:, lags + shift] for shift in (-1, 0, 1))
    peaks = (inner >= before) & (inner > after)
    octaves = np.log2(lags / shortest)
    score = np.where(peaks, inner - _OCTAVE_BIAS * octaves, -1.0)
    top = np.argpartition(-score, _CANDIDATES, axis=1)[:, :_CANDIDATES]
    rows = np.arange(len(score))[:, None]
    strength = score[rows, top]
    pitch = np.log2(_refine(similarity, lags[top]))

    # The last state of each frame means "unvoiced".
    audible = loudness > _SILENCE_BELOW * max(float(loudness.max()), 1e-9)
    local = np.full((len(score), _CANDIDATES + 1), 1.0 - _VOICING_THRESHOLD)
    local[:, :-1] = np.where(audible[:, None], 1.0 - strength, 2.0)
    cost = local[0].copy()
    came_from = np.zeros(local.shape, dtype=np.int64)
    step = np.full((_CANDIDATES + 1, _CANDIDATES + 1), _VOICING_CHANGE_COST)
    step[-1, -1] = 0.0
    for frame in range(1, len(local)):
        step[:-1, :-1] = _JUMP_COST * np.abs(pitch[frame - 1][:, None] - pitch[frame][None, :])
        total = cost[:, None] + step
        came_from[frame] = np.argmin(total, axis=0)
        cost = total[came_from[frame], np.arange(_CANDIDATES + 1)] + local[frame]
    hz = np.zeros(len(local))
    state = int(np.argmin(cost))
    for frame in range(len(local) - 1, -1, -1):
        if state < _CANDIDATES:
            hz[frame] = 2.0 ** pitch[frame, state]
        state = int(came_from[frame, state])
    return hz


def _refine(similarity: Floats, lags: npt.NDArray[np.int64]) -> Floats:
    """Turn integer lags into frequencies using a parabola through the neighbours."""
    rows = np.arange(len(similarity))[:, None]
    before, here, after = (similarity[rows, lags + shift] for shift in (-1, 0, 1))
    bend = before - 2 * here + after
    offset = np.where(np.abs(bend) > 1e-12, 0.5 * (before - after) / np.where(bend, bend, 1), 0)
    exact: Floats = _ANALYSIS_RATE / (lags + np.clip(offset, -0.5, 0.5))
    return exact
