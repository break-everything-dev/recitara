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

_LONGEST_S = 10.0
"""A sound that is mentioned over and over goes back to rest after this long."""

_EXTRA_PAUSE_S = 0.55
"""Added after a mention, so that its sound can come forward."""
_LONGEST_PAUSE_S = 1.2
_NEAR_END_S = 1.5
"""A mention this close to the end of its take blooms in the pause after it."""

_LISTS = re.compile(r",|;|\b(?:and|with|plus)\b", re.IGNORECASE)
_FILLER = re.compile(r"\b(?:an?|the|of|in|on|at|through|from|over|to|by|with|and|some)\b")


@dataclass(frozen=True, slots=True)
class Moment:
    """When a sound is mentioned, once or several times in a row."""

    cue: SoundCue
    begin_s: float
    """The first mention starts."""
    peak_s: float
    """The first mention ends."""
    end_s: float
    """The last mention ends."""


def choose_moments(script: ChapterScript, timeline: Timeline) -> list[Moment]:
    """Return the cues to perform, in order.

    The same sound twice within a few seconds is one longer moment. Beyond that, sounds
    need air between them: when everything is illustrated, nothing stands out.
    """
    chosen: list[Moment] = []
    for cue in sorted(script.cues, key=lambda c: c.at):
        end_s = timeline.time_of(cue.until)
        moment = Moment(cue, timeline.time_of(cue.at), end_s, end_s)
        if chosen and moment.begin_s - chosen[-1].end_s < _MERGE_WITHIN_S:
            if same_sound(cue.sound, chosen[-1].cue.sound):
                if end_s - chosen[-1].begin_s < _LONGEST_S:
                    chosen[-1] = replace(chosen[-1], end_s=end_s)
                continue
            if end_s - chosen[-1].end_s < _APART_S:
                continue
        recent = [m for m in chosen if end_s - m.end_s < 60.0]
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
                    wanted = min(pauses[index] + _EXTRA_PAUSE_S, _LONGEST_PAUSE_S)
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
