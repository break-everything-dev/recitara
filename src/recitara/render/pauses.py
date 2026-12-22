"""How long to be silent between two utterances.

The base values come from ``PauseSettings``; this module knows how a reader varies them.
``docs/rendering.md`` has the resulting table.
"""

import zlib
from collections.abc import Sequence
from itertools import pairwise

import numpy as np

from recitara.domain.book import Chapter, ParagraphKind
from recitara.domain.delivery import Delivery, Emotion, Loudness, Vocalisation
from recitara.domain.script import ChapterScript, SegmentKind
from recitara.domain.settings import PauseSettings, ProductionSettings
from recitara.render.phrasing import is_tag, last_mark
from recitara.render.utterances import Utterance

_SPREAD = 0.24
"""Standard deviation of the logarithm: people pause unevenly, sometimes much longer and
rarely much shorter than usual."""
_EXTREMES = (0.65, 1.7)

# Factors on ``PauseSettings.sentence``.
_COMMA_TO_SPEECH = 0.42
_CLAUSE = 0.55
_CUT_AT_COMMA = 0.3
_SPEECH_TO_TAG = 0.33
_EXCLAIMED_TO_TAG = 0.38
_TAG_TO_SPEECH = 0.8
_TRAILING_OFF = 1.35
_VERSE_LINE = 0.8

# Factors on ``PauseSettings.paragraph``.
_INTO_DIALOGUE = 0.85
_NEW_SCENE = 1.4
_STANZA_OR_LETTER = 1.15
_BEFORE_HEADING = 1.4

_QUICK_EXCHANGE = 0.7
_QUICK_LINE_CHARS = 60
_BETWEEN_HEADINGS = 0.55

_URGENT = frozenset({Emotion.ANGRY, Emotion.AFRAID, Emotion.TENSE, Emotion.SURPRISED})
_GRAVE = frozenset({Emotion.SOLEMN, Emotion.SAD, Emotion.TENDER})


def plan_pauses(
    chapter: Chapter,
    script: ChapterScript,
    utterances: Sequence[Utterance],
    settings: ProductionSettings,
) -> list[float]:
    """Return the silence after every utterance in seconds; the last is the chapter's end."""
    pauses: list[float] = []
    for before, after in pairwise(utterances):
        usual = _between(chapter, script, before, after, settings.pauses)
        # The shorter a pause, the more it belongs to the sentence and the less it varies.
        spread = _SPREAD * min(1.0, usual / max(settings.pauses.sentence, 0.01))
        chance = _chance(settings.seed, before.id, spread) if settings.variation else 1.0
        pauses.append(usual * _mood(before.delivery, after.delivery) * chance)
    return [*pauses, settings.pauses.chapter_end] if utterances else []


def pause_inside(text: str, settings: PauseSettings) -> float:
    """Return the silence after ``text`` when one sentence had to be cut in two."""
    return settings.sentence * _after_mark(last_mark(text))


def _between(
    chapter: Chapter,
    script: ChapterScript,
    before: Utterance,
    after: Utterance,
    base: PauseSettings,
) -> float:
    if before.paragraph == after.paragraph:
        return _same_paragraph(chapter, before, after, base)
    if before.kind is SegmentKind.HEADING:
        both = after.kind is SegmentKind.HEADING
        return base.after_heading * (_BETWEEN_HEADINGS if both else 1.0)
    if _scene_break_between(chapter, before, after):
        return base.scene_break
    if after.kind is SegmentKind.HEADING:
        return base.paragraph * _BEFORE_HEADING
    if _new_scene(script, before, after):
        return base.paragraph * _NEW_SCENE
    if before.kind is SegmentKind.DIALOGUE and after.kind is SegmentKind.DIALOGUE:
        if before.speaker == after.speaker:
            return base.paragraph
        quick = max(_length(before), _length(after)) < _QUICK_LINE_CHARS
        return base.speaker_change * (_QUICK_EXCHANGE if quick else 1.0)
    if after.kind is SegmentKind.DIALOGUE:
        return base.paragraph * _INTO_DIALOGUE
    kinds = {chapter.paragraph_at(u.start).kind for u in (before, after)}
    special = kinds & {ParagraphKind.VERSE, ParagraphKind.LETTER}
    return base.paragraph * (_STANZA_OR_LETTER if special else 1.0)


def _same_paragraph(
    chapter: Chapter, before: Utterance, after: Utterance, base: PauseSettings
) -> float:
    text = chapter.slice(before.start, before.end)
    mark = last_mark(text)
    if before.kind is SegmentKind.DIALOGUE and after.kind is not SegmentKind.DIALOGUE:
        if not is_tag(chapter, before, after):
            return base.sentence
        return base.sentence * (_SPEECH_TO_TAG if mark == "," else _EXCLAIMED_TO_TAG)
    if after.kind is SegmentKind.DIALOGUE and before.kind is not SegmentKind.DIALOGUE:
        return base.sentence * (_COMMA_TO_SPEECH if mark == "," else _TAG_TO_SPEECH)
    if before.speaker != after.speaker:
        return base.speaker_change
    if text.rstrip(" \t").endswith("\n") and mark not in ".!?…":
        return base.sentence * _VERSE_LINE
    return base.sentence * _after_mark(mark)


def _after_mark(mark: str) -> float:
    if mark in ",)":
        return _CUT_AT_COMMA
    if mark in ";:—–-":
        return _CLAUSE
    if mark == "…":
        return _TRAILING_OFF
    return 1.0 if mark in ".!?" else _CUT_AT_COMMA / 2


def _mood(before: Delivery, after: Delivery) -> float:
    """Urgent speech leaves less room, grave speech takes its time."""
    factor = 1.0
    for delivery in (before, after):
        urgent = (
            delivery.emotion in _URGENT
            or delivery.loudness is Loudness.SHOUT
            or Vocalisation.PANTING in delivery.vocalisations
        )
        strength = 0.5 + delivery.intensity / 2
        if urgent:
            factor *= 1.0 - 0.18 * strength
        elif delivery.emotion in _GRAVE:
            factor *= 1.0 + 0.15 * strength
        factor /= delivery.pace**0.3
    return min(max(factor, 0.6), 1.5)


def _chance(seed: int, utterance_id: str, spread: float) -> float:
    random = np.random.default_rng([seed, zlib.crc32(utterance_id.encode())])
    shortest, longest = _EXTREMES
    return min(max(float(np.exp(random.normal(0.0, spread))), shortest), longest)


def _length(utterance: Utterance) -> int:
    return utterance.end - utterance.start


def _scene_break_between(chapter: Chapter, before: Utterance, after: Utterance) -> bool:
    return any(
        p.kind is ParagraphKind.BREAK and before.end <= p.start and p.end <= after.start
        for p in chapter.paragraphs
    )


def _new_scene(script: ChapterScript, before: Utterance, after: Utterance) -> bool:
    return any(before.paragraph < s.first_paragraph <= after.paragraph for s in script.scenes)
