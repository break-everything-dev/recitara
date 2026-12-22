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
from recitara.render.utterances import Utterance

_HUMAN_VARIATION = 0.1

# Factors on ``PauseSettings.sentence``.
_WITHIN_SENTENCE = 0.4
_CLAUSE = 0.65
_SPEECH_TO_TAG = 0.45
_EXCLAIMED_TO_TAG = 0.55
_TAG_TO_SPEECH = 0.75
_TRAILING_OFF = 1.35
_VERSE_LINE = 0.8

# Factors on ``PauseSettings.paragraph``.
_INTO_DIALOGUE = 0.85
_NEW_SCENE = 1.7
_STANZA_OR_LETTER = 1.15
_BEFORE_HEADING = 1.6

_QUICK_EXCHANGE = 0.7
_QUICK_LINE_CHARS = 60
_BETWEEN_HEADINGS = 0.55

_URGENT = frozenset({Emotion.ANGRY, Emotion.AFRAID, Emotion.TENSE, Emotion.SURPRISED})
_GRAVE = frozenset({Emotion.SOLEMN, Emotion.SAD, Emotion.TENDER})
_CLOSERS = "”’\"')]} \t\n\r\u00a0"


def plan_pauses(
    chapter: Chapter,
    script: ChapterScript,
    utterances: Sequence[Utterance],
    settings: ProductionSettings,
) -> list[float]:
    """Return the silence after every utterance in seconds; the last is the chapter's end."""
    pauses = [
        _between(chapter, script, before, after, settings.pauses)
        * _mood(before.delivery, after.delivery)
        * _human(settings.seed, before.id)
        for before, after in pairwise(utterances)
    ]
    return [*pauses, settings.pauses.chapter_end] if utterances else []


def pause_inside(text: str, settings: PauseSettings) -> float:
    """Return the silence after ``text`` when one sentence had to be cut in two."""
    return settings.sentence * _after_mark(_last_mark(text))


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
    mark = _last_mark(text)
    if before.kind is SegmentKind.DIALOGUE and after.kind is not SegmentKind.DIALOGUE:
        # “Go,” said he. / “Go!” cried the ghost. / “Go.” He went.
        words = chapter.slice(after.start, after.end).lstrip()
        if mark == ",":
            return base.sentence * _SPEECH_TO_TAG
        if words[:1].islower():
            return base.sentence * _EXCLAIMED_TO_TAG
        return base.sentence
    if after.kind is SegmentKind.DIALOGUE and before.kind is not SegmentKind.DIALOGUE:
        return base.sentence * (_WITHIN_SENTENCE if mark == "," else _TAG_TO_SPEECH)
    if before.speaker != after.speaker:
        return base.speaker_change
    if text.rstrip(" \t").endswith("\n") and mark not in ".!?…":
        return base.sentence * _VERSE_LINE
    return base.sentence * _after_mark(mark)


def _after_mark(mark: str) -> float:
    if mark in ",)":
        return _WITHIN_SENTENCE
    if mark in ";:—–-":
        return _CLAUSE
    if mark == "…":
        return _TRAILING_OFF
    return 1.0 if mark in ".!?" else _WITHIN_SENTENCE / 2


def _last_mark(text: str) -> str:
    """Return the last punctuation mark, or a space if the text just stops."""
    bare = text.rstrip(_CLOSERS)
    if bare.endswith(("...", ". . .")):
        return "…"
    return bare[-1] if bare and not bare[-1].isalnum() else " "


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


def _human(seed: int, utterance_id: str) -> float:
    random = np.random.default_rng([seed, zlib.crc32(utterance_id.encode())])
    return 1.0 + float(random.uniform(-_HUMAN_VARIATION, _HUMAN_VARIATION))


def _length(utterance: Utterance) -> int:
    return utterance.end - utterance.start


def _scene_break_between(chapter: Chapter, before: Utterance, after: Utterance) -> bool:
    return any(
        p.kind is ParagraphKind.BREAK and before.end <= p.start and p.end <= after.start
        for p in chapter.paragraphs
    )


def _new_scene(script: ChapterScript, before: Utterance, after: Utterance) -> bool:
    return any(before.paragraph < s.first_paragraph <= after.paragraph for s in script.scenes)
