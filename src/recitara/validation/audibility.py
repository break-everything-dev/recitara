"""Is there a clear voice, at a sensible level and speed? Needs no speech recognition."""

import re
from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from recitara.domain.clip import AudioClip, Samples
from recitara.domain.report import AudibilityCheck, Verdict

_FRAME_S = 0.02
_FLOOR_DB = -120.0
_SILENCE_DB = -60.0
_BELOW_LOUDEST_DB = 40.0
"""A frame this far below the loudest one is a pause, whatever its absolute level."""

_VOICE_BELOW_LOUDEST_DB = 30.0

_LETTERS_PER_S = 14.0
"""How fast an unhurried reader gets through a text. Letters are steadier than words."""
_BREATH_S = 0.4
"""Slack for very short lines, where one drawn-out vowel changes everything."""


@dataclass(frozen=True, slots=True)
class _Limit:
    """Beyond ``warn`` a listener notices; beyond ``fail`` nobody would accept it."""

    warn: float
    fail: float

    def exceeded_by(self, value: float) -> Verdict:
        if value > self.fail:
            return Verdict.FAIL
        return Verdict.WARN if value > self.warn else Verdict.PASS


_CLIPPED = _Limit(warn=0.001, fail=0.01)
_GAP_S = _Limit(warn=1.6, fail=2.5)
_SLOWNESS = _Limit(warn=2.6, fail=3.6)
_HASTE = _Limit(warn=2.4, fail=3.3)
_OFFSET = _Limit(warn=0.03, fail=0.2)
_FAINT_DB = _Limit(warn=38.0, fail=46.0)
_FAINT_WHISPER_DB = _Limit(warn=50.0, fail=56.0)
_STEADY_DB = 1.5


def check_audibility(clip: AudioClip, text: str, *, quiet: bool = False) -> AudibilityCheck:
    """Measure ``clip``, which should contain a voice reading ``text``.

    ``text`` only serves to judge the speed. ``quiet`` accepts a whisper.
    """
    if clip.duration_s < _FRAME_S:
        return _silent("The recording is empty.")
    if not np.isfinite(clip.samples).all():
        return _silent("The recording is damaged: it contains invalid samples.")
    samples = clip.samples if clip.samples.ndim == 1 else clip.samples.mean(axis=1)
    offset = abs(float(samples.mean()))
    levels = _levels(samples - samples.mean(), clip.sample_rate)
    active = levels > max(_SILENCE_DB, float(levels.max()) - _BELOW_LOUDEST_DB)
    if not active.any():
        return _silent("Nothing can be heard: the recording is silent.")

    loudness = _mean_level(levels[active])
    voiced = np.flatnonzero(active)
    gap = _longest_gap(voiced)
    speech_s = float(voiced[-1] - voiced[0] + 1) * _FRAME_S
    clipped = _clipped_share(samples)
    faint = _FAINT_WHISPER_DB if quiet else _FAINT_DB
    findings = [
        (faint.exceeded_by(-loudness), f"The voice is very faint ({loudness:.0f} dB)."),
        (_CLIPPED.exceeded_by(clipped), f"The sound is distorted: {clipped:.1%} is clipped."),
        (_GAP_S.exceeded_by(gap), f"There is a gap of {gap:.1f} s in the middle."),
        (_OFFSET.exceeded_by(offset), "The waveform is off centre, which causes clicks."),
        *_pace(text, speech_s - max(0.0, gap - 1.0)),
    ]
    if active.all() and float(levels.std()) < _STEADY_DB and speech_s > 0.25:
        findings.append((Verdict.FAIL, "There is a steady noise where a voice should be."))
    problems = tuple(message for verdict, message in findings if verdict is not Verdict.PASS)
    return AudibilityCheck(
        verdict=_worst(verdict for verdict, _ in findings),
        loudness_db=round(loudness, 1),
        peak_db=round(_db(float(np.abs(samples).max())), 1),
        clipped_share=clipped,
        silent_share=round(1.0 - len(voiced) / len(levels), 3),
        longest_silence_s=round(gap, 2),
        words_per_minute=round(60 * len(text.split()) / speech_s, 1),
        problems=problems,
    )


def voice_after(clip: AudioClip, moment_s: float) -> float:
    """Return for how many seconds something loud can be heard after ``moment_s``."""
    samples = clip.samples if clip.samples.ndim == 1 else clip.samples.mean(axis=1)
    if clip.duration_s < _FRAME_S or not np.isfinite(samples).all():
        return 0.0
    levels = _levels(samples - samples.mean(), clip.sample_rate)
    # Stricter than for silence: the echo of the last word is not a voice.
    loud = levels > max(_SILENCE_DB, float(levels.max()) - _VOICE_BELOW_LOUDEST_DB)
    return float(loud[int(moment_s / _FRAME_S) :].sum()) * _FRAME_S


def _pace(text: str, speech_s: float) -> list[tuple[Verdict, str]]:
    letters = len(re.findall(r"\w", text))
    if not letters:
        return []
    usual = letters / _LETTERS_PER_S + _BREATH_S
    slowness = speech_s / usual
    return [
        (_SLOWNESS.exceeded_by(slowness), f"Far too slow or too long: {speech_s:.1f} s."),
        (_HASTE.exceeded_by(1 / slowness), f"Far too fast or too short: {speech_s:.1f} s."),
    ]


def _levels(samples: Samples, sample_rate: int) -> npt.NDArray[np.float64]:
    """Return the level of each 20 ms frame in dB relative to full scale."""
    frame = max(1, int(_FRAME_S * sample_rate))
    count = len(samples) // frame
    power = np.square(samples[: count * frame].reshape(count, frame), dtype=np.float64).mean(axis=1)
    levels: npt.NDArray[np.float64] = 10 * np.log10(np.maximum(power, 10 ** (_FLOOR_DB / 10)))
    return levels


def _mean_level(levels: npt.NDArray[np.float64]) -> float:
    return float(10 * np.log10(np.power(10, levels / 10).mean()))


def _db(amplitude: float) -> float:
    return max(_FLOOR_DB, 20 * float(np.log10(max(amplitude, 1e-9))))


def _longest_gap(voiced: npt.NDArray[np.int64]) -> float:
    """Return the longest pause between two sounds, in seconds. Silence at the ends is fine."""
    return float(np.diff(voiced).max() - 1) * _FRAME_S if len(voiced) > 1 else 0.0


def _clipped_share(samples: Samples) -> float:
    """Return the share of samples stuck at the limit; a single one there is just a peak."""
    stuck = np.abs(samples) >= 0.999
    return float((stuck[1:] & stuck[:-1]).mean())


def _worst(verdicts: Iterable[Verdict]) -> Verdict:
    order = (Verdict.PASS, Verdict.WARN, Verdict.FAIL)
    return max(verdicts, key=order.index, default=Verdict.PASS)


def _silent(problem: str) -> AudibilityCheck:
    return AudibilityCheck(
        verdict=Verdict.FAIL,
        loudness_db=_FLOOR_DB,
        peak_db=_FLOOR_DB,
        clipped_share=0.0,
        silent_share=1.0,
        problems=(problem,),
    )
