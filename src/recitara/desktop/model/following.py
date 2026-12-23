"""Finds the words that are heard at a moment of the recording."""

import re
from collections.abc import Mapping, Sequence

from recitara.contract.projects import TimelineEntry
from recitara.desktop.model.prose import TextRange

_END = re.compile(r"[.!?…][\"'”’)]*\s+")
_TITLE = re.compile(r"\b(?:Mrs?|Dr|St|Rev|Hon|Messrs|No)\.\s+$")
_WORTH_A_LIGHT = 40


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


def entry_at(timeline: Sequence[TimelineEntry], time: float) -> TimelineEntry | None:
    """Return what is heard at a moment; in a pause, what was heard last."""
    return next((entry for entry in reversed(timeline) if entry.start_s <= time), None)


def heard_at(
    timeline: Sequence[TimelineEntry],
    segments: Mapping[str, TextRange],
    text: str,
    time: float,
) -> TextRange | None:
    """Return the sentence that is heard at a moment.

    The recording only tells us when a line starts and ends. Inside a long line we assume an
    even pace, which is right to within a few words: good enough for a sentence.
    """
    entry = entry_at(timeline, time)
    segment = segments.get(entry.segment_id) if entry else None
    if entry is None or segment is None:
        return None
    share = min(1.0, (time - entry.start_s) / max(0.1, entry.end_s - entry.start_s))
    position = share * (segment.end - segment.start)
    for start, end in reversed(sentences(text[segment.start : segment.end])):
        if start <= position:
            return TextRange(segment.start + start, segment.start + end)
    return segment
