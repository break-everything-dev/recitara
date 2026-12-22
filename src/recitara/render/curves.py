"""Slow curves over a whole chapter: fades, swells and the room that speech needs."""

from collections.abc import Sequence

import numpy as np
from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d

from recitara.audio.activity import find_gaps
from recitara.audio.levels import Floats
from recitara.render.cache import read_clip
from recitara.render.timeline import PlacedTake

STEP_S = 0.02

_SPEECH_GAP_S = 0.45
"""Shorter pauses count as speech, so that the background does not pump between words."""
_DUCK_S = 0.3
"""How long the background takes to step back; it starts early enough to be there in time."""


def times(duration_s: float) -> Floats:
    """Return the moments at which all curves of a chapter are defined."""
    return np.arange(int(duration_s / STEP_S) + 2, dtype=np.float64) * STEP_S


def fade(at: Floats, start_s: float, end_s: float, *, in_s: float, out_s: float) -> Floats:
    """Return an amplitude that rises after ``start_s`` and is gone at ``end_s``.

    Two sounds that overlap by their fades keep a constant power together.
    """
    rise = np.clip((at - start_s) / max(in_s, 1e-6), 0, 1)
    fall = np.clip((end_s - at) / max(out_s, 1e-6), 0, 1)
    return np.asarray(np.sin(0.5 * np.pi * rise) * np.sin(0.5 * np.pi * fall))


def swell(at: Floats, begin_s: float, peak_s: float, hold_s: float, decay_s: float) -> Floats:
    """Return a curve that rises from 0 to 1, stays for ``hold_s`` and sinks back."""
    knots = np.array([begin_s, peak_s, peak_s + hold_s, peak_s + hold_s + decay_s])
    height = np.interp(at, knots, [0.0, 1.0, 1.0, 0.0])
    return np.asarray(height * height * (3 - 2 * height))


def speech_ceiling(at: Floats, placed: Sequence[PlacedTake], clearance_db: float) -> Floats:
    """Return how loud, in dB relative to an ordinary line, the background may be.

    While words are spoken it stays ``clearance_db`` below the line being spoken, however
    quiet that line is. In the pauses there is no limit.
    """
    unlimited = 0.0
    ceiling = np.full(len(at), unlimited)
    for one in placed:
        speaking = np.zeros(len(at), dtype=bool)
        speaking[_index(one.start_s, at) : _index(one.end_s, at) + 1] = True
        for gap in find_gaps(read_clip(one.take.audio), shortest_s=_SPEECH_GAP_S):
            start, end = (_index(one.start_s + t, at) for t in (gap.start_s, gap.end_s))
            speaking[start + 1 : end] = False
        ceiling[speaking] = one.level_db - clearance_db
    width = round(_DUCK_S / STEP_S)
    # Lowering first and averaging over the same width can never exceed the ceiling.
    return np.asarray(uniform_filter1d(minimum_filter1d(ceiling, width + 1), width + 1))


def duck(total_db: Floats, ceiling_db: Floats) -> Floats:
    """Return the gain in dB that keeps ``total_db`` under ``ceiling_db``, moving gently."""
    width = round(_DUCK_S / STEP_S)
    reduction = np.maximum(total_db - ceiling_db, 0.0)
    return np.asarray(-uniform_filter1d(maximum_filter1d(reduction, width + 1), width + 1))


def _index(time_s: float, at: Floats) -> int:
    return min(max(round(time_s / STEP_S), 0), len(at) - 1)
