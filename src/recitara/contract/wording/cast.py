"""Sentences about the people in a cast: their parts, how to hear them, what a merge did."""

from collections.abc import Sequence

from recitara.contract.casts import MergeAction, MergeEntry, MergeReport
from recitara.contract.projects import ChapterInfo
from recitara.contract.wording.format import capitalise, chapter_name, count, join, number
from recitara.domain.cast import Character, CharacterRole
from recitara.domain.delivery import Delivery, Emotion, Loudness
from recitara.domain.evidence import Evidence

PARTS = {
    CharacterRole.NARRATOR: "tells the story",
    CharacterRole.MAIN: "leading part",
    CharacterRole.SUPPORTING: "supporting part",
    CharacterRole.MINOR: "small part",
    CharacterRole.GROUP: "several voices together",
}


def part_line(character: Character) -> str:
    """Return "Leading part, 23 lines. Also the Ghost"."""
    words = capitalise(PARTS[character.role])
    if character.role is not CharacterRole.NARRATOR:
        words += f", {count(character.line_count, 'line')}"
    if character.aliases:
        words += f". Also {join(character.aliases)}"
    return words


def place_of(evidence: Evidence, chapters: Sequence[ChapterInfo]) -> str:
    """Say where a quotation stands: "Chapter IV, line 312"."""
    index = evidence.span.chapter
    title = next((c.title for c in chapters if c.index == index), "")
    line, page = evidence.source.line, evidence.source.page
    where = f"page {number(page)}" if page else f"line {number(line)}"
    return f"{chapter_name(title, index)}, {where}"


MANNERS: dict[str, tuple[str, Delivery | None]] = {
    "plain": ("Plainly", None),
    "whisper": ("Whispering", Delivery(loudness=Loudness.WHISPER)),
    "angry": (
        "Angrily",
        Delivery(emotion=Emotion.ANGRY, loudness=Loudness.LOUD, intensity=0.8),
    ),
    "sad": ("Sadly", Delivery(emotion=Emotion.SAD, intensity=0.7)),
    "afraid": ("Afraid", Delivery(emotion=Emotion.AFRAID, intensity=0.7)),
    "amused": ("Amused", Delivery(emotion=Emotion.AMUSED)),
    "tender": ("Tenderly", Delivery(emotion=Emotion.TENDER, loudness=Loudness.SOFT)),
    "shout": ("Shouting", Delivery(loudness=Loudness.SHOUT, intensity=0.9)),
}
"""Ways to try a voice."""

_ACTIONS = {
    MergeAction.REUSED: "The voice from the other book",
    MergeAction.NEW_VOICE: "Known from the other book, but with a new voice",
    MergeAction.ADDED: "Not in the other book, so nothing changes",
    MergeAction.KEPT: "Left as before",
}
"""The service adds why, where there is a reason to give."""


def merge_headline(report: MergeReport) -> str:
    """Say how many voices an import has brought."""
    reused = sum(entry.action is MergeAction.REUSED for entry in report.entries)
    if reused == 0:
        return "Nobody in this book was recognised from the other one."
    return f"{count(reused, 'voice')} from the other book will be heard again."


def merge_line(entry: MergeEntry) -> str:
    """Say what happened to one character, for next to their name."""
    known_as = entry.matched_with
    there = f" (there: {known_as})" if known_as and known_as != entry.name else ""
    note = f" {entry.note}" if entry.note else ""
    return f"{_ACTIONS[entry.action]}{there}.{note}"
