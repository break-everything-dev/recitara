"""Finds the words that are heard at a moment of the recording, and the moment of any words."""

import re
from bisect import bisect_right
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from recitara.contract.editing.lines import TextRange
from recitara.contract.projects import TimelineEntry
from recitara.domain.report import ClipReport
from recitara.domain.script import Segment

_END = re.compile(r"[.!?…][\"'”’)]*\s+")
_TITLE = re.compile(r"\b(?:Mrs?|Dr|St|Rev|Hon|Messrs|No)\.\s+$")
_WORTH_A_LIGHT = 40


@dataclass(frozen=True)
class Passage:
    """Words of a chapter, and when they are heard."""

    start_s: float
    end_s: float
    words: TextRange


def sentences(text: str) -> list[TextRange]:
    """Return the sentences as offsets. Closing quotation marks stay with their sentence."""
    ranges, start = [], 0
    for match in _END.finditer(text):
        # "Mr." and "Rev." end no sentence, and nothing this short needs its own light.
        if match.end() - start < _WORTH_A_LIGHT or _TITLE.search(text[start : match.end()]):
            continue
        ranges.append(TextRange(start, match.end()))
        start = match.end()
    if start < len(text):
        ranges.append(TextRange(start, len(text)))
    return ranges


def passages(
    timeline: Sequence[TimelineEntry],
    segments: Iterable[Segment],
    text: str,
    clips: Iterable[ClipReport] = (),
) -> list[Passage]:
    """Return what is heard when, as finely as it is known.

    The timeline knows where every line of the script starts and ends. A long line is recorded
    in several clips, though, and the report of the check knows the start and the words of each.
    """
    lines = {segment.id: TextRange(segment.start, segment.end) for segment in segments}
    parts: dict[str, list[ClipReport]] = defaultdict(list)
    for clip in clips:
        if len(clip.segment_ids) == 1:
            parts[clip.segment_ids[0]].append(clip)
    found: list[Passage] = []
    for entry in timeline:
        line = lines.get(entry.segment_id)
        if line is None:
            continue  # The script was changed since.
        found += _clips(parts[entry.segment_id], line, text) or [
            Passage(entry.start_s, entry.end_s, line)
        ]
    return sorted(found, key=lambda passage: passage.start_s)


def _clips(clips: list[ClipReport], line: TextRange, text: str) -> list[Passage]:
    """Find the words of each clip in its line, or nothing unless all of them are there."""
    found, at = [], line.start
    for clip in sorted(clips, key=lambda c: c.start_s):
        words = _find(clip.expected, text, at, line.end)
        if words is None:
            return []
        at = words.end
        found.append(Passage(clip.start_s, clip.start_s + clip.duration_s, words))
    return found


def _find(words: str, text: str, start: int, end: int) -> TextRange | None:
    """Find words that may be broken into lines in another way."""
    if not words.strip():
        return None
    at = text.find(words, start, end)
    if at >= 0:  # Nearly always, and a hundred times as fast.
        return TextRange(at, at + len(words))
    match = re.compile(r"\s+".join(map(re.escape, words.split()))).search(text, start, end)
    return TextRange(*match.span()) if match else None


def heard_at(heard: Sequence[Passage], text: str, time: float) -> TextRange | None:
    """Return the sentence that is heard at a moment; in a pause, the one heard last.

    Inside of a passage we assume an even pace, which is right to within a few words: good
    enough for a sentence.
    """
    index = bisect_right(heard, time, key=lambda passage: passage.start_s) - 1
    if index < 0:
        return None
    passage = heard[index]
    start, end = passage.words
    share = min(1.0, (time - passage.start_s) / max(0.1, passage.end_s - passage.start_s))
    position = share * (end - start)
    said = next((s for s in reversed(sentences(text[start:end])) if s.start <= position), None)
    return TextRange(start + said.start, start + said.end) if said else passage.words


def moment_of(heard: Sequence[Passage], text: str, offset: int) -> float | None:
    """Return when the sentence at a place in the text begins to be heard."""
    passage = next((p for p in heard if p.words.start <= offset < p.words.end), None)
    if passage is None:
        # Between two passages is a blank; what follows it is meant.
        later = [p for p in heard if p.words.start > offset]
        return min(later, key=lambda p: p.words.start).start_s if later else None
    start, end = passage.words
    said = next(s for s in reversed(sentences(text[start:end])) if s.start <= offset - start)
    return passage.start_s + said.start / (end - start) * (passage.end_s - passage.start_s)
