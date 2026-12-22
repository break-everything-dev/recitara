"""Puts audible breaths where a speaker would take them: before, after and between phrases."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from recitara.audio.activity import find_gaps
from recitara.audio.levels import from_db, speech_level_db
from recitara.audio.noise import breath
from recitara.audio.spectrum import outline, spectra
from recitara.audio.tone import fade_edges
from recitara.domain.clip import AudioClip, Samples

_CLEARANCE_S = 0.04
"""Silence between a breath and the nearest word."""
_GAP_EDGE_S = 0.06
"""How much of a pause stays next to the words, so that their last sounds can fade."""


@dataclass(frozen=True, slots=True)
class Breath:
    """One breath, relative to the level of the speech around it."""

    inwards: bool
    duration_s: float
    level_db: float
    rest_s: float = 0.03
    """Silence after it."""


def add_breaths(
    clip: AudioClip,
    *,
    before: Sequence[Breath] = (),
    between: Sequence[Breath] = (),
    after: Sequence[Breath] = (),
    phrase_gap_s: float = 0.09,
    seed: int = 0,
) -> AudioClip:
    """Insert breaths into a mono clip. Words are moved apart, never covered.

    ``between`` is played at every pause inside the clip that is at least ``phrase_gap_s``
    long, which is where the speaker already stops.
    """
    rate = clip.sample_rate
    maker = _BreathMaker(clip, seed)
    parts: list[Samples] = []
    if before:
        parts += [maker.make(before), _silence(_CLEARANCE_S, rate)]
    position = 0
    for gap in find_gaps(clip, shortest_s=phrase_gap_s) if between else []:
        # The breath takes the place of the pause instead of making it longer.
        edge = min(_GAP_EDGE_S, gap.duration_s / 2)
        parts += [
            _faded(clip.samples[position : round((gap.start_s + edge) * rate)], rate),
            maker.make(between),
            _silence(_CLEARANCE_S, rate),
        ]
        position = round((gap.end_s - edge) * rate)
    parts.append(_faded(clip.samples[position:], rate))
    if after:
        parts += [_silence(_CLEARANCE_S, rate), maker.make(after)]
    return AudioClip(np.concatenate(parts), rate)


class _BreathMaker:
    """Makes breaths that sound as if they came from the speaker of one clip."""

    def __init__(self, clip: AudioClip, seed: int) -> None:
        self._rate = clip.sample_rate
        self._level_db = speech_level_db(clip.samples, clip.sample_rate)
        frames = spectra(clip.samples, clip.sample_rate)
        power = np.sum(np.abs(frames) ** 2, axis=1)
        loud = frames[power >= np.percentile(power, 60)]
        self._voice = np.exp(np.mean(np.log(outline(loud, clip.sample_rate) + 1e-9), axis=0))
        self._random = np.random.default_rng(seed)

    def make(self, breaths: Sequence[Breath]) -> Samples:
        parts: list[Samples] = []
        for one in breaths:
            seconds = one.duration_s * float(self._random.uniform(0.88, 1.12))
            level = from_db(self._level_db + one.level_db + float(self._random.uniform(-1.5, 1.5)))
            sound = breath(
                self._rate,
                seconds,
                inwards=one.inwards,
                voice=self._voice,
                seed=int(self._random.integers(1 << 31)),
            )
            parts += [np.asarray(sound * level, dtype=np.float32), _silence(one.rest_s, self._rate)]
        return np.concatenate(parts)


def _faded(samples: Samples, rate: int) -> Samples:
    return fade_edges(samples, rate, fade_in_s=0.005, fade_out_s=0.02)


def _silence(seconds: float, rate: int) -> Samples:
    return np.zeros(round(seconds * rate), dtype=np.float32)
