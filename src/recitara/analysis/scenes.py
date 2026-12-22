"""Pass 3: where a chapter takes place, what runs on behind it and what is heard."""

import re
from collections.abc import Callable, Sequence

from recitara.analysis.answers import BackgroundNote, CueNote, SceneNote, SceneNotes
from recitara.analysis.evidence import locate
from recitara.analysis.passages import (
    BookIndex,
    Passage,
    estimate_tokens,
    in_chunks,
    share_context,
)
from recitara.analysis.people import numbered
from recitara.analysis.questions import Questions, in_parts, load_prompt
from recitara.analysis.rules.sounds import MOST_BEDS, cues_of, scenes_of
from recitara.analysis.segmentation import Piece
from recitara.domain.book import Chapter
from recitara.domain.evidence import Basis
from recitara.domain.script import Ambience, Scene, SoundCue
from recitara.ports import UnusableAnswerError

_MOST_TEXT = 20_000
_MOST_ANSWER = 8_000
_SAME_SOUND = 0.6
"""Share of words two descriptions must have in common to be the same background."""
_SAME_EVENT = 200
"""Characters within which the same cue is one event mentioned twice."""


class SceneReader:
    """Designs the sound of one chapter at a time."""

    def __init__(self, title: str, index: BookIndex, questions: Questions) -> None:
        self._title = title
        self._index = index
        self._questions = questions
        self._budget = share_context(
            questions.context_tokens,
            load_prompt("scenes").system.template,
            most_text=_MOST_TEXT,
            most_answer=_MOST_ANSWER,
        )
        self.problems: list[str] = []
        """Chapters that had to do without the model, for the user to know."""

    def read(
        self, chapter: Chapter, pieces: Sequence[Piece], tick: Callable[[str], None]
    ) -> tuple[tuple[Scene, ...], tuple[SoundCue, ...]]:
        """Scenes that cover the whole chapter, and the cues in it.

        ``tick`` is called before every question, so that the user can watch and stop.
        """
        passages = self._index.of_chapter(chapter)
        if not passages:
            return (), ()
        scenes: list[SceneNote] = []
        cues: list[CueNote] = []

        def ask(part: list[Passage]) -> None:
            before = ""
            if scenes:
                sounds = "; ".join(b.sound for b in scenes[-1].background) or "none"
                before = (
                    f"The chapter so far ended in this scene, which may go on: "
                    f"{scenes[-1].setting}. Background: {sounds}.\n"
                )
            notes = self._questions.ask(
                "scenes",
                SceneNotes,
                max_output_tokens=self._budget.answer_tokens,
                title=self._title,
                chapter=chapter.title or str(chapter.index + 1),
                before=before,
                text=numbered(part),
                first=str(part[0].number),
                last=str(part[-1].number),
            )
            scenes.extend(notes.scenes)
            cues.extend(notes.cues)

        failed: list[UnusableAnswerError] = []
        for part in in_chunks(
            passages, lambda p: estimate_tokens(p.text) + 4, self._budget.text_tokens
        ):
            tick(f"sounds from paragraph {part[0].paragraph.index + 1}")
            in_parts(part, ask, lambda _, error: failed.append(error))
        if failed or not scenes:
            why = str(failed[0]) if failed else "the model found no scenes"
            self.problems.append(f"Chapter {chapter.index + 1} got its sounds by rule: {why}")
        if not scenes:
            by_rule = scenes_of(chapter, pieces, self._index)
            return by_rule, cues_of(chapter, pieces, by_rule, self._index)
        placed = self._scenes(chapter, scenes)
        return placed, self._cues(chapter, cues, placed)

    def _scenes(self, chapter: Chapter, notes: Sequence[SceneNote]) -> tuple[Scene, ...]:
        """Make the scenes cover every paragraph once, whatever numbers the model gave."""
        first_number = self._index.passage(chapter.index, chapter.paragraphs[0].index).number
        last_number = first_number + len(chapter.paragraphs) - 1
        starts: dict[int, SceneNote] = {}
        for note in notes:
            if first_number <= note.first_paragraph <= last_number:
                starts.setdefault(note.first_paragraph, note)
        if not starts:
            starts = {first_number: notes[0]}
        ordered = sorted(starts)
        ordered[0], starts[first_number] = first_number, starts[ordered[0]]
        scenes: list[Scene] = []
        for n, start in enumerate(ordered):
            end = ordered[n + 1] - 1 if n + 1 < len(ordered) else last_number
            note = starts[start]
            earlier = scenes[-1].ambience if scenes else ()
            scenes.append(
                Scene(
                    id=f"c{chapter.index}-scene{n}",
                    first_paragraph=chapter.paragraphs[start - first_number].index,
                    last_paragraph=chapter.paragraphs[end - first_number].index,
                    setting=note.setting,
                    mood=note.mood,
                    room=note.room,
                    ambience=self._ambience(note, start, earlier),
                )
            )
        return tuple(scenes)

    def _ambience(
        self, note: SceneNote, start: int, earlier: Sequence[Ambience]
    ) -> tuple[Ambience, ...]:
        beds: dict[str, Ambience] = {}
        for background in note.background:
            if not background.sound:
                continue
            sound = _known_wording(background.sound, earlier)
            beds.setdefault(sound, self._bed(background, sound, start))
        return tuple(beds.values())[:MOST_BEDS]

    def _bed(self, note: BackgroundNote, sound: str, start: int) -> Ambience:
        proof = locate(note.quote, self._index, note.paragraph or start) if note.quote else None
        reason = note.reason or ("The text mentions it." if proof else "Fits the setting.")
        return Ambience(
            sound=sound,
            basis=Basis.DOCUMENTED if proof else Basis.INFERRED,
            reason=reason,
            evidence=(proof,) if proof else (),
        )

    def _cues(
        self, chapter: Chapter, notes: Sequence[CueNote], scenes: Sequence[Scene]
    ) -> tuple[SoundCue, ...]:
        """Anchor each cue to its words. A cue without words in the text has no place."""
        placed: dict[tuple[int, int], SoundCue] = {}
        for note in notes:
            proof = locate(note.quote, self._index, note.paragraph) if note.sound else None
            if proof is None or proof.span.chapter != chapter.index:
                continue
            paragraph = chapter.paragraph_at(proof.span.start).index
            around = next(s for s in scenes if s.first_paragraph <= paragraph <= s.last_paragraph)
            placed.setdefault(
                (proof.span.start, proof.span.end),
                SoundCue(
                    id="",
                    at=proof.span.start,
                    until=proof.span.end,
                    # The same words as the background let the background swell.
                    sound=_known_wording(note.sound, around.ambience),
                    reason=note.reason or "The text mentions it.",
                    evidence=(proof,),
                ),
            )
        kept: list[SoundCue] = []
        for _, cue in sorted(placed.items()):
            again = any(
                cue.at - other.at < _SAME_EVENT and _alike(cue.sound, other.sound) for other in kept
            )
            if not again:
                kept.append(cue.model_copy(update={"id": f"c{chapter.index}-cue{len(kept)}"}))
        return tuple(kept)


def _known_wording(sound: str, beds: Sequence[Ambience]) -> str:
    """Use the wording of a background that is already there for the same sound."""
    return next((bed.sound for bed in beds if _alike(sound, bed.sound)), sound)


def _alike(one: str, other: str) -> bool:
    a, b = (set(re.findall(r"\w{3,}", text.lower())) for text in (one, other))
    return bool(a and b) and len(a & b) / len(a | b) >= _SAME_SOUND
