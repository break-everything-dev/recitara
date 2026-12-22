"""Decides how each take differs from the way the engine would say it on its own.

A speech engine reads every sentence as if it were the only one: the same height, the same
speed, the same fall at the end. One take sounds human, a hundred of them do not. People
start a paragraph higher than they end it, throw away a "said he", keep their voice up when
a sentence goes on, and never do the same thing twice. The numbers were measured on
volunteers reading public-domain books; ``docs/rendering.md`` has them.

Everything is seeded, so the same script always gets the same reading.
"""

import zlib
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import groupby

import numpy as np

from recitara.audio.levels import Floats
from recitara.audio.treatment import Treatment
from recitara.domain.book import Chapter
from recitara.domain.script import SegmentKind
from recitara.domain.settings import ProductionSettings, ReadingStyle
from recitara.render.phrasing import goes_on, is_tag
from recitara.render.utterances import Utterance

# Chance: standard deviations of narration. Characters vary less, so that they stay
# recognisable, and plain reading varies less than dramatic reading.
_PITCH_SD = 0.8
_TEMPO_SD = 0.06
_LEVEL_SD_DB = 0.7
_BEND_SD = 1.2
_CHARACTERS = 0.7
_PLAIN = 0.6

# The arc of a paragraph, from its first sentence to its last.
_ARC_PITCH = (0.6, -0.6)
_ARC_LEVEL_DB = (0.4, -0.4)
_KEPT_UP = 1.5
"""Semitones by which a sentence falls less if the paragraph goes on after it."""

# A tag is hurried over. The longer it is, the more it is narration like any other.
_TAG_CHARS = 45
_TAG_TEMPO = 1.2
_TAG_PITCH = -1.5
_TAG_LEVEL_DB = -2.5
_TAG_KEPT_UP = 2.0

# A sentence in two takes: the first must not sound finished, nor the second like a start.
_CUT_END = 4.5
_CUT_START = -3.5

_MOST_PITCH = 2.5
_MOST_BEND = 5.0
_TEMPO_LIMITS = (0.85, 1.25)
_LEVEL_LIMITS_DB = (-4.0, 2.0)


@dataclass(frozen=True, slots=True)
class Nuance:
    """What is done to one take. The default is nothing."""

    pitch: float = 0.0
    """Semitones, for the whole take."""
    start: float = 0.0
    """Semitones at the first word, gone within a second."""
    end: float = 0.0
    """Semitones at the last word; positive keeps the voice up."""
    tempo: float = 1.0
    level_db: float = 0.0

    def treatment(self) -> Treatment:
        """Return what changes the recording. The level is set in the mix."""
        return Treatment(
            pitch_semitones=self.pitch, start_semitones=self.start, end_semitones=self.end
        )


def plan_nuances(
    chapter: Chapter, utterances: Sequence[Utterance], settings: ProductionSettings
) -> list[Nuance]:
    """Return the nuance of every utterance, in order."""
    if settings.variation == 0:
        return [Nuance() for _ in utterances]
    nuances: list[Nuance] = []
    for _, group in groupby(utterances, key=lambda u: u.paragraph):
        paragraph = list(group)
        for index, utterance in enumerate(paragraph):
            before = paragraph[index - 1] if index else None
            after = paragraph[index + 1] if index + 1 < len(paragraph) else None
            place = index / (len(paragraph) - 1) if len(paragraph) > 1 else 0.5
            nuances.append(_nuance(chapter, before, utterance, after, place, settings))
    return nuances


def _nuance(
    chapter: Chapter,
    before: Utterance | None,
    this: Utterance,
    after: Utterance | None,
    place: float,
    settings: ProductionSettings,
) -> Nuance:
    amount = settings.variation
    amount *= 1.0 if settings.reading_style is ReadingStyle.DRAMATIC else _PLAIN
    chance = np.random.default_rng([settings.seed, zlib.crc32(this.id.encode()), this.take])
    character = this.kind is SegmentKind.DIALOGUE
    share = amount * (_CHARACTERS if character else 1.0)
    pitch, tempo, level, start, end = share * _bounded(chance.standard_normal(5))
    pitch, level = _PITCH_SD * pitch, _LEVEL_SD_DB * level
    start, end = _BEND_SD * start, _BEND_SD * end
    tempo = float(np.exp(_TEMPO_SD * tempo))

    if this.kind is SegmentKind.NARRATION:
        pitch += amount * float(np.interp(place, (0, 1), _ARC_PITCH))
        level += amount * float(np.interp(place, (0, 1), _ARC_LEVEL_DB))
        if after is not None:
            end += amount * _KEPT_UP
    # What follows is grammar rather than chance: it applies in full unless switched off.
    if before is not None and is_tag(chapter, before, this):
        weight = min(1.0, _TAG_CHARS / (this.end - this.start))
        pitch += _TAG_PITCH * weight
        level += _TAG_LEVEL_DB * weight
        tempo *= _TAG_TEMPO**weight
        end += _TAG_KEPT_UP * weight if after is not None else 0.0
    if after is not None and goes_on(chapter, this, after):
        end = _CUT_END
    if before is not None and goes_on(chapter, before, this):
        start = _CUT_START
    return Nuance(
        pitch=_within(pitch, -_MOST_PITCH, _MOST_PITCH),
        start=_within(start, -_MOST_BEND, _MOST_BEND),
        end=_within(end, -_MOST_BEND, _MOST_BEND),
        tempo=_within(tempo, *_TEMPO_LIMITS),
        level_db=_within(level, *_LEVEL_LIMITS_DB),
    )


def _bounded(draws: Floats) -> Floats:
    """Leave out the rare extremes: in a book of ten thousand lines they would turn up."""
    return np.asarray(np.clip(draws, -2.0, 2.0))


def _within(value: float, lowest: float, highest: float) -> float:
    # Rounded, because the numbers become part of a take's key.
    return round(float(min(max(value, lowest), highest)), 3)
