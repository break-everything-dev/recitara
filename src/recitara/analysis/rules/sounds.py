"""Scenes, backgrounds and sound cues from a list of words. Few, but each with its reason."""

import re
from collections import Counter
from collections.abc import Iterator, Sequence

from recitara.analysis.evidence import cite
from recitara.analysis.passages import BookIndex
from recitara.analysis.rules.sound_words import BEDS, CUES, PLACES, SoundWord
from recitara.analysis.segmentation import Piece, narration_only
from recitara.domain.book import Chapter, Paragraph, ParagraphKind
from recitara.domain.evidence import Basis
from recitara.domain.script import Ambience, Room, Scene, SoundCue

MOST_BEDS = 2
"""Backgrounds per scene. More than two are mud."""
_SAME_EVENT = 600
"""Characters within which a sound that is mentioned again has not happened again."""
_UNREAL = re.compile(
    # Said of sounds nobody hears now: denied, imagined, compared, planned, remembered.
    r"\b(?:no|not|never|without|nor|if|like|as|though|would|could|should|might|must|shall|will|"
    r"thought|imagined|dreamed|dreamt|remembered|expected|hoped|feared|had|heard of|used to|"
    r"sooner|than)\b[^.;:!?]{0,40}$",
    re.IGNORECASE,
)
_TIME_PASSES = re.compile(
    r"\b(?:The|That|One|On\s+the|[Tt]he\s+next|Next|All\s+that|Late\s+that)\s+(?:\w+\s+){0,2}"
    r"(?:morning|evening|night|afternoon|day)\b|\b\w+\s+(?:minutes|hours|days|weeks|months|years)\s+"
    r"(?:later|after)\b|\b[Aa]t\s+(?:half-past|\w+\s+o['’]clock|midnight|dawn|noon|daybreak)\b"
)


def scenes_of(chapter: Chapter, pieces: Sequence[Piece], index: BookIndex) -> tuple[Scene, ...]:
    """Cut the chapter where time passes, and give each scene the sounds it mentions."""
    narration = narration_only(chapter, pieces)
    scenes: list[Scene] = []
    for number, group in enumerate(_split(chapter, narration)):
        setting, room = _place(narration[group[0].start : group[-1].end])
        scenes.append(
            Scene(
                id=f"c{chapter.index}-scene{number}",
                first_paragraph=group[0].index,
                last_paragraph=group[-1].index,
                setting=setting,
                room=room,
                ambience=_beds(chapter, narration, group, index),
            )
        )
    return tuple(scenes)


def cues_of(
    chapter: Chapter, pieces: Sequence[Piece], scenes: Sequence[Scene], index: BookIndex
) -> tuple[SoundCue, ...]:
    """Every sound the narrator says is heard, once per event.

    That includes the words that brought a background into its scene: there it swells.
    """
    narration = narration_only(chapter, pieces)
    heard = set(_heard(CUES, narration, 0, len(narration)))
    for scene in scenes:
        for bed in scene.ambience:
            for proof in bed.evidence:
                heard.add((proof.span.start, proof.span.end, bed.sound))
    cues: list[SoundCue] = []
    last_heard: dict[str, int] = {}
    for start, end, sound in sorted(heard):
        if start < last_heard.get(sound, -_SAME_EVENT) + _SAME_EVENT:
            continue
        last_heard[sound] = start
        cues.append(
            SoundCue(
                id=f"c{chapter.index}-cue{len(cues)}",
                at=start,
                until=end,
                sound=sound,
                reason="The narrator says it is heard.",
                evidence=(cite(index.at(chapter, start), start, end),),
            )
        )
    return tuple(cues)


def _heard(
    words: Sequence[SoundWord], text: str, start: int, end: int
) -> Iterator[tuple[int, int, str]]:
    for word in words:
        for match in word.pattern.finditer(text, start, end):
            if not _UNREAL.search(text, max(0, match.start() - 60), match.start()):
                yield match.start(), match.end(), word.sound


def _split(chapter: Chapter, narration: str) -> list[list[Paragraph]]:
    groups: list[list[Paragraph]] = [[]]
    for paragraph in chapter.paragraphs:
        starts_later = _TIME_PASSES.match(narration, paragraph.start, paragraph.end) is not None
        after_break = groups[-1] and groups[-1][-1].kind is ParagraphKind.BREAK
        spoken_yet = any(p.kind is not ParagraphKind.HEADING for p in groups[-1])
        if after_break or (starts_later and spoken_yet):
            groups.append([])
        groups[-1].append(paragraph)
    return [group for group in groups if group]


def _place(text: str) -> tuple[str, Room]:
    votes = Counter({number: len(p.pattern.findall(text)) for number, p in enumerate(PLACES)})
    number, count = votes.most_common(1)[0]
    # A place that is merely mentioned is not where the scene is set.
    if count < 2 or count * 2 <= votes.total():
        return "", Room.NONE
    return PLACES[number].setting, PLACES[number].room


def _beds(
    chapter: Chapter, narration: str, group: Sequence[Paragraph], index: BookIndex
) -> tuple[Ambience, ...]:
    beds: dict[str, Ambience] = {}
    for paragraph in group:
        # "The storm raged all that night. The next morning ..." and the storm is over.
        moments = _TIME_PASSES.finditer(narration, paragraph.start, paragraph.end)
        now = max((moment.start() for moment in moments), default=paragraph.start)
        for start, end, sound in sorted(_heard(BEDS, narration, now, paragraph.end)):
            if sound not in beds:
                beds[sound] = Ambience(
                    sound=sound,
                    basis=Basis.DOCUMENTED,
                    reason="The narrator mentions it in this scene.",
                    evidence=(cite(index.at(chapter, start), start, end),),
                )
    return tuple(beds.values())[:MOST_BEDS]
