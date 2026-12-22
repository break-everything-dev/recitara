"""The complete reading with a language model, as if nobody had read the book before."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from recitara.analysis.lines import LineReader
from recitara.analysis.merging import join_entries, returning
from recitara.analysis.passages import BookIndex
from recitara.analysis.people import Entry, PeopleReader
from recitara.analysis.questions import Questions
from recitara.analysis.recognising import is_first_reading, recognise
from recitara.analysis.scenes import SceneReader
from recitara.analysis.segmentation import Piece
from recitara.analysis.voices import describe_voices
from recitara.domain.book import Book
from recitara.domain.cast import NARRATOR_ID, Cast, Character, CharacterRole
from recitara.domain.script import ChapterScript
from recitara.ports import Progress


@dataclass(frozen=True, slots=True)
class ModelReading:
    """What the model made of the book. Ids are those of the reading, not of the known cast."""

    cast: Cast
    scripts: tuple[ChapterScript, ...]
    returned: Mapping[str, str]
    """People whom the model recognised from an earlier book: id here to id there."""
    warnings: tuple[str, ...]


def read_with_model(
    book: Book,
    pieces: Mapping[int, list[Piece]],
    questions: Questions,
    known: Sequence[Character],
    wanted: set[int],
    progress: Progress,
) -> ModelReading:
    """Read the whole book; scripts only for the ``wanted`` chapters.

    ``known`` people are never mentioned to the model, with one exception: the first time a
    cast from another book is used, it is asked who of them returns.
    """
    title = book.metadata.title
    index = BookIndex(book)
    reader = PeopleReader(title, index, questions, progress)
    people = join_entries(title, reader.read(), reader.storytellers, questions)
    found = describe_voices(
        title, book.metadata.language, people.entries, index, questions, progress
    )
    returned = _who_returns(title, people.entries, found, known, questions)
    teller = next(
        (c.id for e, c in zip(people.entries, found, strict=True) if e is people.storyteller), None
    )
    narrator = Character(id=NARRATOR_ID, name="Narrator", role=CharacterRole.NARRATOR)
    lines = LineReader(
        title, Cast(characters=(narrator, *found), narrator_is=teller), index, questions
    )
    scenes = SceneReader(title, index, questions)
    scripts: list[ChapterScript] = []
    chapters = [chapter for chapter in book.chapters if chapter.index in wanted]
    for done, chapter in enumerate(chapters):
        name = chapter.title or f"Chapter {chapter.index + 1}"

        def tick(what: str, done: int = done, name: str = name) -> None:
            progress.update("script", done, len(chapters), f"{name}: {what}")

        own = pieces[chapter.index]
        segments = lines.read(chapter, own, tick)
        chapter_scenes, cues = scenes.read(chapter, own, tick)
        scripts.append(
            ChapterScript(
                chapter=chapter.index, segments=segments, scenes=chapter_scenes, cues=cues
            )
        )
    progress.update("script", len(chapters), len(chapters), "")
    return ModelReading(
        lines.cast,
        tuple(scripts),
        returned,
        (*reader.problems, *lines.problems, *scenes.problems),
    )


def _who_returns(
    title: str,
    entries: Sequence[Entry],
    found: Sequence[Character],
    known: Sequence[Character],
    questions: Questions,
) -> dict[str, str]:
    """Names settle who returns from an earlier book. The model is asked about the rest."""
    if not known or not is_first_reading(known):
        return {}
    ids = recognise(found, known)
    strangers = [Entry.of(c) for c in known if c.id not in ids.values()]
    unknown = [n for n, character in enumerate(found) if character.id not in ids]
    if not strangers or not unknown:
        return {}
    answer = returning(title, strangers, [entries[n] for n in unknown], questions)
    return {found[unknown[n]].id: known_id for n, known_id in answer.items()}
