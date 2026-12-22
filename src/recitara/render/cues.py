"""Decides which mentioned sounds are heard, and makes room for them.

A cue is a moment in the reading, not yet a sound: see ``soundstage`` for that.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace

from recitara.domain.script import Ambience, ChapterScript, SoundCue
from recitara.render.timeline import Timeline

_MERGE_WITHIN_S = 6.0
_APART_S = 3.5
_PER_MINUTE = 6

_BLOOM_S = 1.1
"""Silence after a mention in which its sound can come forward."""
_LONGEST_BLOOM_PAUSE_S = 1.2
_NEAR_END_S = 1.5
"""A mention this close to the end of its take blooms in the pause after it."""

_LISTS = re.compile(r",|;|\b(?:and|with|plus)\b", re.IGNORECASE)
_FILLER = re.compile(r"\b(?:an?|the|of|in|on|at|through|from|over|to|by|with|and|some)\b")


@dataclass(frozen=True, slots=True)
class Moment:
    """When a sound is mentioned."""

    cue: SoundCue
    begin_s: float
    end_s: float


def choose_moments(script: ChapterScript, timeline: Timeline) -> list[Moment]:
    """Return the cues to perform, in order.

    The same sound twice within a few seconds is one longer moment. Beyond that, sounds
    need air between them: when everything is illustrated, nothing stands out.
    """
    chosen: list[Moment] = []
    for cue in sorted(script.cues, key=lambda c: c.at):
        moment = Moment(cue, timeline.time_of(cue.at), timeline.time_of(cue.until))
        if chosen and moment.begin_s - chosen[-1].end_s < _MERGE_WITHIN_S:
            if same_sound(cue.sound, chosen[-1].cue.sound):
                chosen[-1] = replace(chosen[-1], end_s=moment.end_s)
                continue
            if moment.end_s - chosen[-1].end_s < _APART_S:
                continue
        recent = [m for m in chosen if moment.end_s - m.end_s < 60.0]
        if len(recent) < _PER_MINUTE:
            chosen.append(moment)
    return chosen


def make_room(
    moments: Sequence[Moment], timeline: Timeline, pauses: Sequence[float]
) -> list[float]:
    """Lengthen the pauses in which a sound should bloom, moderately."""
    roomy = list(pauses)
    for moment in moments:
        for index, placed in enumerate(timeline.placed[:-1]):
            if placed.start_s <= moment.end_s <= placed.end_s + 0.01:
                if placed.end_s - moment.end_s < _NEAR_END_S:
                    wanted = min(pauses[index] + _BLOOM_S / 2, _LONGEST_BLOOM_PAUSE_S)
                    roomy[index] = max(roomy[index], wanted)
                break
    return roomy


def matching(ambiences: Sequence[Ambience], sound: str) -> Ambience | None:
    """Return the background sound that ``sound`` is a mention of, if any."""
    return next((one for one in ambiences if same_sound(one.sound, sound)), None)


def same_sound(ambience: str, mention: str) -> bool:
    """Whether two descriptions mean the same thing: 'rustling leaves', 'leaves rustle'.

    A background made of several things ('rain and thunder') only matches as a whole:
    turning up the rain would not give us the thunder.
    """
    ours, theirs = _words(ambience), _words(mention)
    if not ours or not theirs:
        return False
    if ours == theirs or ours < theirs:
        return True
    return theirs < ours and not _LISTS.search(ambience)


def _words(description: str) -> frozenset[str]:
    words = re.findall(r"[^\W\d_]+", _FILLER.sub(" ", description.lower()))
    return frozenset(_stem(word) for word in words)


def _stem(word: str) -> str:
    return re.sub(r"(?:ing|ed|es|s|e)$", "", word) if len(word) > 4 else word
