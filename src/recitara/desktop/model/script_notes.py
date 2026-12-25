"""What stands in the margins of the script, and which note is open for writing."""

from collections.abc import Callable, Container
from dataclasses import dataclass
from enum import StrEnum
from typing import NamedTuple
from urllib.parse import urlsplit

from recitara.contract.editing.lines import TextRange, needs_check
from recitara.contract.wording.format import capitalise, chapter_name, count, number
from recitara.desktop.model.attribution import goes_on
from recitara.desktop.model.delivery import describe_delivery
from recitara.domain.cast import UNKNOWN_ID, Cast
from recitara.domain.evidence import Evidence
from recitara.domain.script import ChapterScript, Scene, Segment, SoundCue

NOBODY = "Nobody yet"
"""The name of whoever says a line that belongs to no one we know."""


class NoteKind(StrEnum):
    """What a note in the margin is about."""

    LINE = "line"
    SCENE = "scene"
    CUE = "cue"
    NEW = "new"
    """A sound that does not exist yet."""


@dataclass(frozen=True)
class OpenNote:
    """The one note that can be written in at a time."""

    kind: NoteKind
    id: str
    """Of the line, the scene or the sound; for a new sound, of the line it belongs to."""
    words: TextRange | None = None
    """Where a new sound goes, if words were marked for it."""


class NameNote(NamedTuple):
    """Who speaks, and how, next to the line where it begins."""

    line: str
    speaker: str
    name: str
    """Empty if the same voice goes on in another manner."""
    how: str
    unsure: bool


def name_of(cast: Cast, speaker: str) -> str:
    """Return the name of whoever says a line."""
    character = cast.get(speaker)
    return character.name if character else NOBODY


def names_beside(
    script: ChapterScript, voiced: Container[str], name: Callable[[str], str]
) -> list[NameNote]:
    """Return what stands in the left margin.

    ``voiced`` has everybody with a pen of their own. Nothing is written for the narrator, nor
    if the same voice goes on in the same manner.
    """
    notes, before = [], None
    for segment in script.segments:
        if segment.speaker not in voiced and segment.speaker != UNKNOWN_ID:
            continue
        how = describe_delivery(segment.delivery)
        named = not goes_on(segment, before)
        news = named or before is None or describe_delivery(before.delivery) != how
        before = segment
        if news:
            notes.append(
                NameNote(
                    line=segment.id,
                    speaker=segment.speaker,
                    name=name(segment.speaker) if named else "",
                    how=how if named else f"then {how or 'plainly'}",
                    unsure=named and needs_check(segment),
                )
            )
    return notes


def about_line(segment: Segment, name: str) -> str:
    """Return "Mrs. Umney, softly, to check", for people who hear the page."""
    how = describe_delivery(segment.delivery)
    parts = (name, how, "to check" if needs_check(segment) else "")
    return ", ".join(part for part in parts if part)


def scene_anchor(script: ChapterScript, scene: Scene) -> str:
    """Return the line next to which a scene is noted: its first."""
    found = (s.id for s in script.segments if s.paragraph >= scene.first_paragraph)
    return next(found, "")


def scene_of(script: ChapterScript, segment: Segment) -> Scene | None:
    """Return the scene a line belongs to."""
    return next(
        (s for s in script.scenes if s.first_paragraph <= segment.paragraph <= s.last_paragraph),
        None,
    )


def sounds_in(script: ChapterScript, segment: Segment) -> list[SoundCue]:
    """Return the sounds that a line mentions."""
    return [cue for cue in script.cues if cue.at < segment.end and cue.until > segment.start]


def background_words(scene: Scene) -> str:
    """Return what is heard behind a scene, in one line."""
    return "; ".join(capitalise(bed.sound) for bed in scene.ambience) or "No background sound"


NEWCOMER = "+"
"""Stands for somebody who is not in the cast yet. No id can look like this."""


def speakers_for(cast: Cast, script: ChapterScript, segment: Segment) -> list[tuple[str, str]]:
    """Return everybody who could say a line, as id and name.

    People who speak in this chapter come first; in a cast of fifty that saves a search. Whoever
    has reached the end without finding them can add them there.
    """
    present = {s.speaker for s in script.segments}
    people = sorted(cast.characters, key=lambda c: (c.id not in present, c.name.casefold()))
    known = [*((c.id, c.name) for c in people), (NEWCOMER, "Somebody new…")]
    return known if cast.get(segment.speaker) else [(segment.speaker, NOBODY), *known]


def place_words(evidence: Evidence, title: str) -> str:
    """Return "Chapter IV, line 312": where a quotation stands in the file."""
    source = evidence.source
    where = f"page {number(source.page)}" if source.page else f"line {number(source.line)}"
    return f"{chapter_name(title, evidence.span.chapter)}, {where}"


def checks_words(lines: int) -> str:
    """Return "3 lines to check"."""
    return f"{count(lines, 'line')} to check" if lines else "Nothing to check in this chapter"


def found_words(
    *, title: str, author: str, licence: str, page: str, server: str, synthetic: bool
) -> str:
    """Return "Rain on glass, by A. Recordist, CC0.": the recording that words led to.

    With it comes who says that it may be used, and who we have it from.
    """
    if not title:
        return ""
    if synthetic:
        return f"{title}, made by Recitara itself."
    recording = ", ".join(p for p in (title, author and f"by {author}", licence) if p)
    places = " and ".join(dict.fromkeys(urlsplit(one).hostname or one for one in page.split("; ")))
    if server and places:
        return (
            f"{recording}. Licence stated at {places}, file from {server.replace('; ', ' and ')}."
        )
    return f"{recording}."
