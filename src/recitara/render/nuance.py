"""Decides how each take differs from the way the engine would say it on its own.

A speech engine reads every sentence as if it were the only one: the same tune, the same
speed, the same loudness. One take sounds human, a hundred of them do not. People start a
paragraph higher than they end it, throw away a "said he", keep their voice up when a
sentence goes on, and never do the same thing twice. The numbers were measured on
volunteers reading public-domain books; ``docs/rendering.md`` has them.

Everything is seeded, so the same script always gets the same reading.
"""

import zlib
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import groupby

import numpy as np

from recitara.domain.book import Chapter, ParagraphKind
from recitara.domain.engine import EngineCapabilities
from recitara.domain.script import SegmentKind
from recitara.domain.settings import ProductionSettings, ReadingStyle
from recitara.render.phrasing import goes_on, is_tag
from recitara.render.utterances import Utterance

# Chance: standard deviations, cut off at twice their size.
_PITCH_SD = 0.6
_TEMPO_SD = 0.06
_LEVEL_SD_DB = 0.8
_PLAIN = 0.6
"""Plain reading varies less than dramatic reading."""

_ARC = (0.6, -0.6)
"""Semitones from the first sentence of a paragraph to its last."""

_STRENGTH = 0.9
"""How far the melody moves towards what a person would do, if the engine never varies it."""
_SENTENCE_FALL = (-5.0, 2.5)
"""Semitones from start to end of the last phrase of a sentence: mean, standard deviation."""

# A tag is hurried over. The longer it is, the more it is narration like any other.
_TAG_CHARS = 45
_TAG_TEMPO = 1.2
_TAG_PITCH = -1.5
_TAG_LEVEL_DB = -2.0
_TAG_STRENGTH = 0.6
_TAG_FALL = (-1.0, 0.5)

# A sentence in two takes: the first must not sound finished, nor the second like a start.
_CUT_STRENGTH = 0.9
_CUT_FALL = (0.0, 1.0)
_CUT_START = -3.5


@dataclass(frozen=True, slots=True)
class Nuance:
    """What is done to one take. The default is nothing."""

    pitch: float = 0.0
    """Semitones, for the whole take."""
    start: float = 0.0
    """Semitones at the first word, gone before the middle of its phrase."""
    tempo: float = 1.0
    level_db: float = 0.0
    phrasing: float = 0.0
    """0 leaves the tune of the phrases inside the take alone, 1 makes it all our own."""
    ending: float = 0.0
    """The same for the last phrase."""
    fall: tuple[float, float] = _SENTENCE_FALL
    """What the last phrase should do from start to end: mean and spread in semitones."""
    seed: int = 0


def plan_nuances(
    chapter: Chapter,
    utterances: Sequence[Utterance],
    settings: ProductionSettings,
    capabilities: EngineCapabilities,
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
            chance = np.random.default_rng(
                [settings.seed, zlib.crc32(utterance.id.encode()), utterance.take]
            )
            if before is not None and is_tag(chapter, before, utterance):
                nuances.append(_tag(utterance, after, chance, capabilities))
            else:
                nuances.append(
                    _line(chapter, before, utterance, after, place, chance, settings, capabilities)
                )
    return nuances


def _line(
    chapter: Chapter,
    before: Utterance | None,
    this: Utterance,
    after: Utterance | None,
    place: float,
    chance: np.random.Generator,
    settings: ProductionSettings,
    capabilities: EngineCapabilities,
) -> Nuance:
    amount = settings.variation
    amount *= 1.0 if settings.reading_style is ReadingStyle.DRAMATIC else _PLAIN
    pitch, tempo, level = amount * np.clip(chance.standard_normal(3), -2.0, 2.0)
    pitch *= _PITCH_SD
    if this.kind is SegmentKind.NARRATION:
        pitch += amount * float(np.interp(place, (0, 1), _ARC))
    strength = amount * _STRENGTH * capabilities.melody_sameness
    if _has_its_own_tune(chapter, this):
        strength = 0.0
    ending, fall = strength, _SENTENCE_FALL
    if after is None:
        ending = 0.0  # Paragraphs still close, as they do when the engine is left alone.
    elif goes_on(chapter, this, after):
        ending, fall = _CUT_STRENGTH, _CUT_FALL
    resumes = before is not None and goes_on(chapter, before, this)
    return Nuance(
        pitch=_rounded(pitch),
        start=_CUT_START if resumes else 0.0,
        tempo=_rounded(1.0 + _TEMPO_SD * tempo),
        level_db=_rounded(_LEVEL_SD_DB * level),
        phrasing=_rounded(min(1.0, strength)),
        ending=_rounded(min(1.0, ending)),
        fall=fall,
        seed=int(chance.integers(1 << 31)),
    )


def _tag(
    this: Utterance,
    after: Utterance | None,
    chance: np.random.Generator,
    capabilities: EngineCapabilities,
) -> Nuance:
    weight = min(1.0, _TAG_CHARS / (this.end - this.start))
    level = _rounded(_TAG_LEVEL_DB * weight)
    if capabilities.speaks_in_context:
        return Nuance(level_db=level)
    return Nuance(
        pitch=_rounded(_TAG_PITCH * weight),
        tempo=_rounded(_TAG_TEMPO**weight),
        level_db=level,
        ending=_rounded(_TAG_STRENGTH * weight) if after is not None else 0.0,
        fall=_TAG_FALL,
        seed=int(chance.integers(1 << 31)),
    )


def _has_its_own_tune(chapter: Chapter, utterance: Utterance) -> bool:
    """Whether the text decides on the melody: verse has a metre, headings are announced."""
    verse = chapter.paragraph_at(utterance.start).kind is ParagraphKind.VERSE
    return verse or utterance.kind is SegmentKind.HEADING


def _rounded(value: float) -> float:
    # The numbers become part of a take's key.
    return round(float(value), 3)
