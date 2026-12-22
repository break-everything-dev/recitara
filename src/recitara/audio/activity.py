"""Finds out where in a clip somebody is making a sound."""

from dataclasses import dataclass

import numpy as np

from recitara.audio.levels import LEVEL_STEP_S, level_track
from recitara.audio.tone import fade_edges
from recitara.domain.clip import AudioClip

_EDGE_BELOW_PEAK_DB = 48.0
"""Quiet enough to keep a breath or a final "f", loud enough to ignore engine hiss."""
_PAUSE_BELOW_PEAK_DB = 34.0
_LEAD_S = 0.02
_TAIL_S = 0.05
_FLOOR_DBFS = -72.0
_NOTHING = 1e-4


@dataclass(frozen=True, slots=True)
class Gap:
    """A stretch without speech inside a clip."""

    start_s: float
    end_s: float

    @property
    def duration_s(self) -> float:
        """Length in seconds."""
        return self.end_s - self.start_s


def is_silent(clip: AudioClip) -> bool:
    """Whether there is nothing to hear from beginning to end."""
    return float(np.max(np.abs(clip.samples), initial=0.0)) < _NOTHING


def trim_silence(clip: AudioClip, *, lead_s: float = _LEAD_S, tail_s: float = _TAIL_S) -> AudioClip:
    """Cut the silence an engine leaves around its speech, and make the edges clickless.

    ``lead_s`` and ``tail_s`` stay, so that a soft onset or a dying vowel is never cut. A
    clip that is silent throughout is returned as it is, for validation to complain about.
    """
    level = level_track(clip.samples, clip.sample_rate)
    if len(level) == 0:
        return clip
    loud = np.flatnonzero(level > max(float(level.max()) - _EDGE_BELOW_PEAK_DB, _FLOOR_DBFS))
    if len(loud) == 0:
        return clip
    step = LEVEL_STEP_S * clip.sample_rate
    start = max(0, round(loud[0] * step - lead_s * clip.sample_rate))
    end = min(len(clip.samples), round((loud[-1] + 1) * step + tail_s * clip.sample_rate))
    kept = fade_edges(clip.samples[start:end], clip.sample_rate, fade_in_s=0.008, fade_out_s=0.03)
    return AudioClip(kept, clip.sample_rate)


def find_gaps(clip: AudioClip, *, shortest_s: float) -> list[Gap]:
    """Return the pauses between the first and the last sound of a clip."""
    level = level_track(clip.samples, clip.sample_rate)
    if len(level) == 0:
        return []
    quiet = level < max(float(level.max()) - _PAUSE_BELOW_PEAK_DB, _FLOOR_DBFS)
    edges = np.flatnonzero(np.diff(np.concatenate([[0], quiet.astype(int), [0]])))
    return [
        Gap(a * LEVEL_STEP_S, b * LEVEL_STEP_S)
        for a, b in zip(edges[::2], edges[1::2], strict=True)
        if a > 0 and b < len(quiet) and (b - a) * LEVEL_STEP_S >= shortest_s
    ]
