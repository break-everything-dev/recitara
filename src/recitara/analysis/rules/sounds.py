"""Scenes, backgrounds and sound cues from words for places, weather and noises.

It follows the story paragraph by paragraph: where people are, whether it is dark, whether it
rains. A new scene begins where the background changes. A sound that is mentioned becomes a
cue; if it belongs to the background, the background swells there and sinks back.
"""

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field, replace

from recitara.analysis.evidence import cite
from recitara.analysis.passages import BookIndex
from recitara.analysis.rules.places import LEAVES, Place
from recitara.analysis.rules.sound_words import (
    CUES,
    DARK,
    LASTING,
    LIGHT,
    WEATHER,
    WEATHER_ENDS,
    SoundWord,
)
from recitara.analysis.rules.whereabouts import (
    ENOUGH,
    Clue,
    altogether,
    clues,
    is_unreal,
    settled,
)
from recitara.analysis.segmentation import Piece, narration_only
from recitara.domain.book import Chapter, Paragraph, ParagraphKind
from recitara.domain.evidence import Basis, Evidence
from recitara.domain.script import Ambience, Room, Scene, SoundCue

MOST_BEDS = 2
"""Backgrounds per scene. More than two are mud."""
_SAME_EVENT = 600
"""Characters within which a sound that is mentioned again has not happened again."""
_CLEAR = 1.5
"""How much more must speak for one place than for the next, if no paragraph settles it."""
_TIME_PASSES = re.compile(
    r"\b(?:The|That|One|On\s+the|[Tt]he\s+next|Next|All\s+that|Late\s+that)\s+(?:\w+\s+){0,2}"
    r"(?:morning|evening|night|afternoon|day)\b|\b\w+\s+(?:minutes|hours|days|weeks|months|years)\s+"
    r"(?:later|after)\b|\b[Aa]t\s+(?:half-past|\w+\s+o['’]clock|midnight|dawn|noon|daybreak)\b"
)


@dataclass(frozen=True, slots=True)
class _Moment:
    """The state of the world in one paragraph."""

    place: Place | None = None
    place_proof: Evidence | None = None
    is_dark: bool = False
    weather: tuple[SoundWord, Evidence] | None = None
    lasting: tuple[tuple[str, Evidence], ...] = ()

    def background(self) -> tuple[Ambience, ...]:
        """At most two sounds: the place, then the weather, then the rest."""
        of_place = [
            Ambience(
                sound=sound,
                basis=Basis.INFERRED,
                reason=f"The scene is set {self.place.setting}.",
                evidence=(self.place_proof,) if self.place_proof else (),
            )
            for sound in self.place_sounds()
            if self.place
        ]
        mentioned = [*([self.weather_sound()] if self.weather else ()), *self.lasting]
        beds = [
            Ambience(
                sound=sound,
                basis=Basis.DOCUMENTED,
                reason="The narrator mentions it in this scene.",
                evidence=(proof,),
            )
            for sound, proof in mentioned
        ]
        return (*of_place[:1], *beds, *of_place[1:])[:MOST_BEDS]

    def place_sounds(self) -> tuple[str, ...]:
        """What is always heard here, at this time of day."""
        if self.place is None:
            return ()
        return self.place.by_night if self.is_dark else self.place.by_day

    def weather_sound(self) -> tuple[str, Evidence]:
        """The weather as it is heard from here."""
        assert self.weather is not None
        word, proof = self.weather
        is_inside = self.place is not None and not self.place.is_outdoors
        return (word.indoors if is_inside else word.sound), proof

    def setting(self) -> str:
        """Where and when, in words."""
        if self.place is None:
            return ""
        return f"{self.place.setting}, at night" if self.is_dark else self.place.setting


@dataclass(slots=True)
class _Stretch:
    """Paragraphs that share one background: a scene in the making."""

    paragraphs: list[Paragraph]
    moment: _Moment
    background: tuple[Ambience, ...] = ()


@dataclass(slots=True)
class _Notes:
    """What has been found in one chapter."""

    scenes: list[_Stretch] = field(default_factory=list)
    heard: set[tuple[int, int, str]] = field(default_factory=set)


class SoundRules:
    """Reads chapters in order and remembers where the last one ended."""

    def __init__(self, index: BookIndex) -> None:
        self._index = index
        self._now = _Moment()

    def read(
        self, chapter: Chapter, pieces: Sequence[Piece]
    ) -> tuple[tuple[Scene, ...], tuple[SoundCue, ...]]:
        """The scenes of a chapter, which cover all of it, and its cues."""
        narration = narration_only(chapter, pieces)
        notes = _Notes()
        for start, end, sound in _heard(CUES, narration, 0, len(narration)):
            notes.heard.add((start, end, sound))
        for group in _split(chapter, narration):
            here = [clues(chapter.text, narration, p.start, p.end) for p in group]
            self._now = self._opening(chapter, group, here)
            is_new = True
            for paragraph, found in zip(group, here, strict=True):
                self._now = self._after(chapter, narration, paragraph, found)
                self._note(chapter, narration, paragraph, notes, is_new=is_new)
                is_new = False
        return self._scenes(chapter, notes), self._cues(chapter, notes)

    # --- Following the story ---------------------------------------------------------------

    def _opening(
        self, chapter: Chapter, group: Sequence[Paragraph], here: list[dict[str, Clue]]
    ) -> _Moment:
        """Where a stretch of time begins. The weather of the last one is over."""
        moves = [n for n, found in enumerate(here) if settled(found, None)]
        first = moves[0] if moves else len(here)
        told = [n for n, p in enumerate(group) if p.kind is not ParagraphKind.HEADING]
        is_early = first in told[:2]
        before = self._now
        if before.place:
            setting = before.place.setting
            goes_back = bool(moves) and not is_early and setting in here[first]
            until = first if goes_back else first + 1
            if any(setting in found for found in here[:until]):
                return replace(before, weather=None, lasting=())
        if is_early:  # described a sentence or two after the action has begun
            clue = settled(here[first], None)
        else:
            clue = None if moves else _clearest(altogether(here))
        if clue is None:
            return _Moment()
        return _Moment(clue.place, self._proof(chapter, clue.start, clue.end))

    def _after(
        self, chapter: Chapter, narration: str, paragraph: Paragraph, found: dict[str, Clue]
    ) -> _Moment:
        """What a paragraph changes about the world."""
        now = self._now
        if (clue := settled(found, now.place)) is not None:
            proof = self._proof(chapter, clue.start, clue.end)
            now = replace(now, place=clue.place, place_proof=proof, lasting=())
        # "The storm raged all that night. The next morning ..." and the storm is over.
        moments = _TIME_PASSES.finditer(narration, paragraph.start, paragraph.end)
        start = max((moment.start() for moment in moments), default=paragraph.start)
        lights = [
            (match.start(), is_dark)
            for pattern, is_dark in ((DARK, True), (LIGHT, False))
            for match in pattern.finditer(narration, start, paragraph.end)
            if not is_unreal(narration, match.start())
        ]
        if lights:
            now = replace(now, is_dark=max(lights)[1])
        begun = 0
        for word in reversed(WEATHER):  # the heaviest last, so that it wins
            for a, b, _ in _heard((word,), narration, start, paragraph.end):
                now = replace(now, weather=(word, self._proof(chapter, a, b)))
                begun = max(begun, a)
        ended = max(
            (m.start() for m in WEATHER_ENDS.finditer(narration, start, paragraph.end)), default=-1
        )
        if ended > begun:
            now = replace(now, weather=None)
        for a, b, sound in _heard(LASTING, narration, start, paragraph.end):
            if all(sound != known for known, _ in now.lasting):
                now = replace(now, lasting=(*now.lasting, (sound, self._proof(chapter, a, b))))
        return now

    def _note(
        self, chapter: Chapter, narration: str, paragraph: Paragraph, notes: _Notes, *, is_new: bool
    ) -> None:
        """Add the paragraph to its scene, and note where the background is mentioned."""
        now, background = self._now, self._now.background()
        sounds = {bed.sound for bed in background}
        last = notes.scenes[-1] if notes.scenes else None
        if last and all(_is_silent(p) for p in last.paragraphs):
            last.moment, last.background = now, background  # a title belongs to what follows
            last.paragraphs.append(paragraph)
        elif last and not is_new and _same(last, now, background):
            last.paragraphs.append(paragraph)
        else:
            notes.scenes.append(_Stretch([paragraph], now, background))
        a, b = paragraph.start, paragraph.end
        if now.place and now.place.stirs and now.place_sounds():
            own = now.place_sounds()[0]
            notes.heard |= {(x, y, own) for x, y in _matches(now.place.stirs, narration, a, b)}
        if not (now.place and now.place.stirs is LEAVES):
            notes.heard |= {(x, y, "rustling leaves") for x, y in _matches(LEAVES, narration, a, b)}
        if now.weather and (sound := now.weather_sound()[0]) in sounds:
            notes.heard |= {(x, y, sound) for x, y, _ in _heard(WEATHER, narration, a, b)}
        notes.heard |= {hit for hit in _heard(LASTING, narration, a, b) if hit[2] in sounds}

    # --- Writing it down -----------------------------------------------------------------------

    def _scenes(self, chapter: Chapter, notes: _Notes) -> tuple[Scene, ...]:
        return tuple(
            Scene(
                id=f"c{chapter.index}-scene{number}",
                first_paragraph=scene.paragraphs[0].index,
                last_paragraph=scene.paragraphs[-1].index,
                setting=scene.moment.setting(),
                room=scene.moment.place.room if scene.moment.place else Room.NONE,
                ambience=scene.background,
            )
            for number, scene in enumerate(notes.scenes)
        )

    def _cues(self, chapter: Chapter, notes: _Notes) -> tuple[SoundCue, ...]:
        cues: list[SoundCue] = []
        last_heard: dict[str, int] = {}
        for start, end, sound in sorted(notes.heard):
            overlaps = bool(cues) and start < cues[-1].until  # "church clock struck"
            if overlaps or start < last_heard.get(sound, -_SAME_EVENT) + _SAME_EVENT:
                continue
            last_heard[sound] = start
            cues.append(
                SoundCue(
                    id=f"c{chapter.index}-cue{len(cues)}",
                    at=start,
                    until=end,
                    sound=sound,
                    reason="The narrator says it is heard.",
                    evidence=(self._proof(chapter, start, end),),
                )
            )
        return tuple(cues)

    def _proof(self, chapter: Chapter, start: int, end: int) -> Evidence:
        return cite(self._index.at(chapter, start), start, end)


def _clearest(everything: dict[str, Clue]) -> Clue | None:
    ranked = sorted(everything.values(), key=lambda clue: -clue.weight)
    if not ranked or ranked[0].weight < ENOUGH:
        return None
    is_clear = len(ranked) == 1 or ranked[0].weight >= _CLEAR * ranked[1].weight
    return ranked[0] if is_clear else None


def _same(scene: _Stretch, now: _Moment, background: tuple[Ambience, ...]) -> bool:
    return scene.moment.setting() == now.setting() and [b.sound for b in scene.background] == [
        b.sound for b in background
    ]


def _is_silent(paragraph: Paragraph) -> bool:
    return paragraph.kind in (ParagraphKind.HEADING, ParagraphKind.BREAK)


def _heard(
    words: Sequence[SoundWord], text: str, start: int, end: int
) -> Iterator[tuple[int, int, str]]:
    for word in words:
        for a, b in _matches(word.pattern, text, start, end):
            yield a, b, word.sound


def _matches(
    pattern: re.Pattern[str], text: str, start: int, end: int
) -> Iterator[tuple[int, int]]:
    for match in pattern.finditer(text, start, end):
        if not is_unreal(text, match.start()):
            yield match.start(), match.end()


def _split(chapter: Chapter, narration: str) -> list[list[Paragraph]]:
    """Cut the chapter at breaks and where time passes."""
    groups: list[list[Paragraph]] = [[]]
    for paragraph in chapter.paragraphs:
        starts_later = _TIME_PASSES.match(narration, paragraph.start, paragraph.end) is not None
        after_break = groups[-1] and groups[-1][-1].kind is ParagraphKind.BREAK
        spoken_yet = any(p.kind is not ParagraphKind.HEADING for p in groups[-1])
        if after_break or (starts_later and spoken_yet):
            groups.append([])
        groups[-1].append(paragraph)
    return [group for group in groups if group]
