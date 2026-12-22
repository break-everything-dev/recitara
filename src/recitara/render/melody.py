"""Draws the melody that is laid over a recording, phrase by phrase.

Engines give every phrase between two breaths the same tune: up, and all the way down. When
people read, the voice stays up before a comma, because more is coming, and each phrase sits
a little higher or lower than the one before.
"""

import numpy as np
from scipy.ndimage import gaussian_filter1d

from recitara.audio.activity import find_gaps
from recitara.audio.levels import Floats
from recitara.audio.treatment import MELODY_STEP_S
from recitara.domain.clip import AudioClip
from recitara.render.nuance import Nuance

_BREATH_S = 0.12
"""A silence this long separates two phrases."""
_KEPT_UP = (2.0, 6.0)
"""Semitones by which a phrase falls less when the sentence goes on after it."""
_PHRASE_SD = 0.8
_ONSET_SD = 2.0
_ONSET = 0.5
"""Share of a phrase over which its start is higher or lower."""
_ENDING = 0.55
_SMOOTH_S = 0.05


def draw_melody(clip: AudioClip, nuance: Nuance) -> tuple[float, ...]:
    """Return semitones to add to ``clip``, one value every ``MELODY_STEP_S`` seconds."""
    if not (nuance.start or nuance.end or nuance.phrasing):
        return ()
    chance = np.random.default_rng(nuance.seed)
    breaths = [(g.start_s + g.end_s) / 2 for g in find_gaps(clip, shortest_s=_BREATH_S)]
    edges = [0.0, *breaths, clip.duration_s]
    at = np.arange(int(clip.duration_s / MELODY_STEP_S) + 2) * MELODY_STEP_S
    curve = np.zeros(len(at))
    last = len(edges) - 2
    for index in range(last + 1):
        start, end = edges[index], edges[index + 1]
        # Drawn even where they are not used, so that one phrase does not change the next.
        height, onset = np.clip(chance.standard_normal(2), -2, 2)
        kept_up = float(chance.uniform(*_KEPT_UP))
        height = nuance.phrasing * _PHRASE_SD * height if last else 0.0
        onset = nuance.phrasing * _ONSET_SD * onset if index else nuance.start
        ending = nuance.end if index == last else nuance.phrasing * kept_up
        inside = (at >= start) & ((at < end) | (index == last))
        place = np.clip((at[inside] - start) / max(end - start, MELODY_STEP_S), 0, 1)
        curve[inside] = height + onset * _falling(place) + ending * _rising(place)
    smooth = gaussian_filter1d(curve, _SMOOTH_S / MELODY_STEP_S, mode="nearest")
    return tuple(round(float(value), 2) for value in smooth)


def _falling(place: Floats) -> Floats:
    return np.asarray(np.clip(1 - place / _ONSET, 0, 1))


def _rising(place: Floats) -> Floats:
    return np.asarray(np.clip((place - 1 + _ENDING) / _ENDING, 0, 1) ** 1.3)
