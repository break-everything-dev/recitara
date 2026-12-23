"""Hearing one voice or one line, exactly as it would sound in the book."""

import io
from collections.abc import Iterator
from dataclasses import dataclass

import soundfile

from recitara.contract.errors import InvalidChangeError, NotFoundError
from recitara.domain.book import Chapter, Paragraph, SourceRef
from recitara.domain.cast import NARRATOR_ID, Cast, Character
from recitara.domain.clip import AudioClip
from recitara.domain.delivery import Delivery
from recitara.domain.script import ChapterScript, Segment, SegmentKind
from recitara.domain.settings import CastMode
from recitara.project.casts import Casts, require_character
from recitara.project.folder import Project
from recitara.project.lexicon import lexicon_for
from recitara.project.production import speech_cache
from recitara.project.scripts import require_script, require_segment
from recitara.project.words import Words
from recitara.project.workspace import Workspace

_GOOD_LENGTH = range(40, 200)
_LONGEST = 600


@dataclass(frozen=True, slots=True)
class Audition:
    """What was said, and how it sounds."""

    text: str
    clip: AudioClip


class Listening:
    """Use cases that return sound at once instead of writing chapters."""

    def __init__(self, workspace: Workspace, casts: Casts, words: Words) -> None:
        self._ws = workspace
        self._casts = casts
        self._words = words

    def audition(
        self,
        project_id: str,
        character_id: str,
        *,
        text: str = "",
        phase: int | None = None,
        delivery: Delivery | None = None,
    ) -> Audition:
        """Let a character speak: ``text``, or else one of their own lines from the book.

        ``phase`` is the position in the character's list of phases; without it the voice
        they start out with is heard.
        """
        project = self._ws.store.open(project_id)
        if len(text) > _LONGEST:
            raise InvalidChangeError(f"An audition can be up to {_LONGEST} characters long.")
        with self._ws.engine_for(project) as engine:
            cast = self._casts.complete(project, engine)
            character = _in_phase(require_character(cast, character_id), phase)
            # The same path as in the book, fed with a book of one line. In the single
            # reader mode everyone sounds like the narrator, which is not the question here.
            manifest = project.manifest()
            line = text.strip() or _own_line(project, character_id)
            page, script = _one_line(line, character_id, delivery)
            clip = self._ws.tools.render_segment(
                page,
                script,
                script.segments[0].id,
                _only(cast, character),
                manifest.settings.model_copy(update={"cast_mode": CastMode.FULL_CAST}),
                engine=engine,
                cache_dir=project.cache_dir / "auditions",
                lexicon=lexicon_for(manifest, cast, project.words()).model_copy(
                    update={"places": ()}
                ),
            )
        return Audition(line, clip)

    def word(
        self, project_id: str, written: str, *, said: str = "", in_sentence: bool = True
    ) -> Audition:
        """Let the narrator say a word, alone or in the first sentence that has it.

        ``said`` is tried without being kept; empty means as the word is said now.
        """
        project = self._ws.store.open(project_id)
        self._words.ensure(project)
        text = written
        if in_sentence and (place := self._words.get(project_id, written).sentence):
            text = place
        with self._ws.engine_for(project) as engine:
            cast = self._casts.complete(project, engine)
            self._words.ask_the_voice(project, engine)
            manifest = project.manifest()
            if said.strip():
                chosen = {**manifest.pronunciations, written: said.strip()}
                manifest = manifest.model_copy(update={"pronunciations": chosen})
            lexicon = lexicon_for(manifest, cast, project.words())
            page, script = _one_line(text, NARRATOR_ID, None)
            clip = self._ws.tools.render_segment(
                page,
                script,
                script.segments[0].id,
                cast,
                manifest.settings,
                engine=engine,
                cache_dir=project.cache_dir / "auditions",
                # The places belong to the book, and this page has only one line.
                lexicon=lexicon.model_copy(update={"places": ()}),
            )
        return Audition(text, clip)

    def preview(self, project_id: str, chapter: int, segment_id: str) -> AudioClip:
        """Return one line of the script as it sounds in the chapter, without ambience."""
        project = self._ws.store.open(project_id)
        script = require_script(project, chapter)
        require_segment(script, segment_id)
        with self._ws.engine_for(project) as engine:
            manifest = project.manifest()
            cast = self._casts.complete(project, engine)
            return self._ws.tools.render_segment(
                project.chapter(chapter),
                script,
                segment_id,
                cast,
                manifest.settings,
                engine=engine,
                cache_dir=speech_cache(project, chapter),
                lexicon=lexicon_for(manifest, cast, project.words()),
            )


def to_wav(clip: AudioClip) -> bytes:
    """Encode a clip as a 16-bit WAV file."""
    buffer = io.BytesIO()
    soundfile.write(buffer, clip.samples, clip.sample_rate, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


def _in_phase(character: Character, phase: int | None) -> Character:
    """Return the character as they sound in one phase, and in no other."""
    if phase is None:
        return character.model_copy(update={"phases": ()})
    if not 0 <= phase < len(character.phases):
        raise NotFoundError(f"{character.name} has no phase {phase}.")
    chosen = character.phases[phase]
    return character.model_copy(
        update={"design": chosen.design, "voices": chosen.voices, "phases": ()}
    )


def _only(cast: Cast, character: Character) -> Cast:
    """Return a cast in which ``character`` speaks for themselves."""
    itself = {"narrator_is": None} if character.id == cast.narrator_is else {}
    return cast.replace(character).model_copy(update=itself)


def _own_line(project: Project, character_id: str) -> str:
    """Find something the character says in the book, or else something the narrator says."""
    lines = list(_lines(project, character_id)) or list(_lines(project, NARRATOR_ID))
    if not lines:
        raise NotFoundError("There is no line to try the voice with. Please type one.")
    fitting = [line for line in lines if len(line) in _GOOD_LENGTH]
    whole = (line for line in fitting if line[0].isupper() or not line[0].isalpha())
    return _shortened(next(whole, None) or next(iter(fitting), None) or max(lines, key=len))


def _lines(project: Project, speaker: str) -> Iterator[str]:
    for chapter in project.book().chapters:
        script = project.script(chapter.index)
        for segment in script.segments if script else ():
            line = " ".join(chapter.slice(segment.start, segment.end).split())
            if line and segment.speaker == speaker and segment.kind is not SegmentKind.HEADING:
                yield line


def _shortened(line: str) -> str:
    """Cut after a sentence if there is one early enough, else after a word."""
    if len(line) <= _GOOD_LENGTH.stop:
        return line
    start = line[: _GOOD_LENGTH.stop]
    sentence = max(start.rfind(mark) for mark in (". ", "! ", "? "))
    return start[: sentence + 1] if sentence > 0 else start.rpartition(" ")[0]


def _one_line(text: str, speaker: str, delivery: Delivery | None) -> tuple[Chapter, ChapterScript]:
    source = SourceRef(file="audition", line=1)
    page = Chapter(
        index=0,
        title="",
        text=text,
        paragraphs=(Paragraph(index=0, start=0, end=len(text), source=source),),
    )
    kind = SegmentKind.NARRATION if speaker == NARRATOR_ID else SegmentKind.DIALOGUE
    segment = Segment(
        id="audition",
        start=0,
        end=len(text),
        paragraph=0,
        kind=kind,
        speaker=speaker,
        delivery=delivery or Delivery(),
    )
    return page, ChapterScript(chapter=0, segments=(segment,))
