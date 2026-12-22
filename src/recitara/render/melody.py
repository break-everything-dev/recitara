"""Draws the melody that is laid over a recording, phrase by phrase.

Engines give every phrase between two breaths the same tune: up, and all the way down. We
measure what each phrase does, decide what a person might have done, and move it part of
the way there. People fall less before a breath than at the end of a sentence, and their
phrases differ far more from one another than those of any engine.
"""

import numpy as np
from scipy.ndimage import gaussian_filter1d

from recitara.audio.activity import find_gaps
from recitara.audio.levels import Floats
from recitara.audio.pitch import PitchTrack, track_pitch
from recitara.audio.treatment import MELODY_STEP_S
from recitara.domain.clip import AudioClip
from recitara.render.nuance import Nuance

_BREATH_S = 0.15
"""A silence this long separates two phrases ..."""
_SHORTEST_PHRASE_S = 0.7
"""... unless one of them would be shorter than this."""
_FALL_BEFORE_BREATH = (-2.0, 3.2)
_USUAL_FALL = -4.0
"""Assumed for a phrase with too little voice in it to measure."""
_EDGE_S = 0.25
"""Voiced time at either end of a phrase that counts as its start and its end."""

_LIFT_LIMITS = (-2.5, 7.0)
_ONSET_SD = 1.1
_HUMP_SD = 0.8
_HUMP_WIDTH = 0.14
_TURN = 0.4
"""Place in the phrase, from 0 to 1, where the onset is over and the lift begins."""
_CURVE_LIMITS = (-4.0, 8.0)
_SMOOTH_S = 0.035


def draw_melody(clip: AudioClip, nuance: Nuance) -> tuple[float, ...]:
    """Return semitones to add to ``clip``, one value every ``MELODY_STEP_S`` seconds."""
    if not (nuance.start or nuance.phrasing or nuance.ending):
        return ()
    chance = np.random.default_rng(nuance.seed)
    edges = _phrases(clip)
    pitch = track_pitch(clip.samples, clip.sample_rate)
    at = np.arange(int(clip.duration_s / MELODY_STEP_S) + 2) * MELODY_STEP_S
    curve = np.zeros(len(at))
    last = len(edges) - 2
    for index in range(last + 1):
        start, end = edges[index], edges[index + 1]
        # Drawn even where they are not used, so that one phrase does not change the next.
        onset, hump, wish = chance.standard_normal(3).clip(-2.7, 2.7)
        centre = chance.uniform(0.3, 0.7)
        strength = nuance.ending if index == last else nuance.phrasing
        mean, spread = nuance.fall if index == last else _FALL_BEFORE_BREATH
        wanted = mean + spread * wish
        lift = np.clip(strength * (wanted - _change(pitch, start, end)), *_LIFT_LIMITS)
        inside = (at >= start) & ((at < end) | (index == last))
        place = np.clip((at[inside] - start) / max(end - start, MELODY_STEP_S), 0, 1)
        curve[inside] = (
            lift * np.clip((place - _TURN) / (1 - _TURN), 0, 1) ** 1.4
            + _onset(nuance, index, onset) * np.clip(1 - place / _TURN, 0, 1)
            + nuance.phrasing * _HUMP_SD * hump * _bell((place - centre) / _HUMP_WIDTH)
        )
    smooth = gaussian_filter1d(
        np.clip(curve, *_CURVE_LIMITS), _SMOOTH_S / MELODY_STEP_S, mode="nearest"
    )
    return tuple(round(float(value), 2) for value in smooth)


def _onset(nuance: Nuance, index: int, chance: float) -> float:
    given = nuance.start if index == 0 else 0.0
    return given or nuance.phrasing * _ONSET_SD * chance


def _phrases(clip: AudioClip) -> list[float]:
    """Return where phrases start, and at last where the clip ends."""
    edges = [0.0]
    for gap in find_gaps(clip, shortest_s=_BREATH_S):
        middle = (gap.start_s + gap.end_s) / 2
        if min(middle - edges[-1], clip.duration_s - middle) > _SHORTEST_PHRASE_S:
            edges.append(middle)
    return [*edges, clip.duration_s]


def _change(pitch: PitchTrack, start: float, end: float) -> float:
    """Return how far the voice moves by itself from the start of a phrase to its end."""
    voiced = pitch.between(start, end)
    count = round(_EDGE_S / pitch.step_s)
    if len(voiced) < 2 * count:
        return _USUAL_FALL
    return float(12 * np.log2(np.median(voiced[-count:]) / np.median(voiced[:count])))


def _bell(distance: Floats) -> Floats:
    return np.asarray(np.exp(-0.5 * distance**2))
