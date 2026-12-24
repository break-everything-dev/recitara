"""Lays the takes out in time and decides how loud each one is."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from recitara.contract.projects import TimelineEntry
from recitara.domain.delivery import Loudness
from recitara.domain.script import ChapterScript
from recitara.domain.settings import ReadingStyle
from recitara.render.speaking import Take
from recitara.render.timing import time_at

HEAD_S = 0.5

_LEVEL_DB = {
    Loudness.WHISPER: -7.0,
    Loudness.SOFT: -3.0,
    Loudness.NORMAL: 0.0,
    Loudness.LOUD: 1.5,
    Loudness.SHOUT: 3.0,
}
"""Relative to ordinary speech. Far less than in life: nobody wants to reach for the volume."""
_KEPT_VARIATION = 0.35
"""Share of the level differences between one speaker's lines that is left alone."""
_MOST_VARIATION_DB = 2.0
_MOST_GAIN_DB = 40.0


@dataclass(frozen=True, slots=True)
class PlacedTake:
    """A take with its place in the chapter."""

    take: Take
    start_s: float
    level_db: float
    """Loudness relative to an ordinary line."""

    @property
    def end_s(self) -> float:
        """When it is over."""
        return self.start_s + self.take.duration_s

    @property
    def gain_db(self) -> float:
        """Gain that brings the recording to ``level_db``, as LUFS."""
        # A take that is (almost) silent has failed; turning up its hiss would not help.
        return min(self.level_db - self.take.loudness_lufs, _MOST_GAIN_DB)


@dataclass(frozen=True, slots=True)
class Timeline:
    """All takes of a chapter in order."""

    placed: tuple[PlacedTake, ...]
    duration_s: float

    def time_of(self, offset: int) -> float:
        """Return when the character at ``offset`` of the chapter is spoken."""
        chosen = self.placed[0]
        for placed in self.placed:
            if placed.take.utterance.start > offset:
                break
            chosen = placed
        inside = time_at(chosen.take.anchors, offset - chosen.take.utterance.start)
        return chosen.start_s + inside

    def entries(self, script: ChapterScript) -> tuple[TimelineEntry, ...]:
        """Return when each segment is heard. Segments without words are left out."""
        spans: dict[str, tuple[float, float]] = {}
        for placed in self.placed:
            for part in placed.take.utterance.parts:
                begin = placed.start_s + self._inside(placed, part.start)
                end = placed.start_s + self._inside(placed, part.end)
                first = spans.get(part.segment_id, (begin, end))[0]
                spans[part.segment_id] = (first, end)
        return tuple(
            TimelineEntry(
                segment_id=s.id, start_s=round(spans[s.id][0], 3), end_s=round(spans[s.id][1], 3)
            )
            for s in script.segments
            if s.id in spans
        )

    @staticmethod
    def _inside(placed: PlacedTake, offset: int) -> float:
        utterance = placed.take.utterance
        if offset <= utterance.start:
            return 0.0
        if offset >= utterance.end:
            return placed.take.duration_s
        return time_at(placed.take.anchors, offset - utterance.start)


def lay_out(takes: Sequence[Take], pauses: Sequence[float], style: ReadingStyle) -> Timeline:
    """Place ``takes`` one after another, each followed by its pause."""
    at = HEAD_S
    placed: list[PlacedTake] = []
    for take, pause, level in zip(takes, pauses, levels(takes, style), strict=True):
        placed.append(PlacedTake(take, at, level))
        at += take.duration_s + pause
    return Timeline(tuple(placed), at)


def levels(takes: Sequence[Take], style: ReadingStyle) -> list[float]:
    """Return the loudness of each take relative to an ordinary line, in dB.

    Every voice ends up equally loud on average. Within one voice some of the variation
    survives, so that the reading breathes.
    """
    groups: dict[tuple[str, Loudness], list[float]] = defaultdict(list)
    for take in takes:
        groups[_group(take)].append(take.loudness_lufs)
    usual = {key: float(np.median(values)) for key, values in groups.items()}
    share = 1.0 if style is ReadingStyle.DRAMATIC else 0.5
    out: list[float] = []
    for take in takes:
        deviation = _KEPT_VARIATION * (take.loudness_lufs - usual[_group(take)])
        kept = min(max(deviation, -_MOST_VARIATION_DB), _MOST_VARIATION_DB)
        effort = share * _LEVEL_DB[take.utterance.delivery.loudness]
        out.append(effort + kept + take.nuance.level_db)
    return out


def _group(take: Take) -> tuple[str, Loudness]:
    return take.utterance.speaker, take.utterance.delivery.loudness
