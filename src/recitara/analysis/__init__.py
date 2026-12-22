"""Turns text into a cast and a script."""

from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from recitara.analysis.existing import combine
from recitara.analysis.lines import LineReader
from recitara.analysis.merging import join_entries
from recitara.analysis.passages import BookIndex
from recitara.analysis.people import Entry, PeopleReader
from recitara.analysis.questions import Questions
from recitara.analysis.rules.reading import read_by_rule
from recitara.analysis.scenes import SceneReader
from recitara.analysis.segmentation import Piece, split_chapter, style_of
from recitara.analysis.voices import describe_voices
from recitara.domain.base import Model
from recitara.domain.book import Book
from recitara.domain.cast import NARRATOR_ID, Cast, Character, CharacterRole
from recitara.domain.script import ChapterScript, verify_coverage
from recitara.ports import LanguageModel, NullProgress, Progress


class Analysis(Model):
    """What we learnt from reading the book."""

    cast: Cast
    scripts: tuple[ChapterScript, ...]
    warnings: tuple[str, ...] = ()
    """Stretches where the model gave no usable answer and the rules stepped in."""


def analyse_book(
    book: Book,
    model: LanguageModel | None,
    *,
    existing_cast: Cast | None = None,
    chapters: Sequence[int] | None = None,
    cache_dir: Path | None = None,
    progress: Progress | None = None,
) -> Analysis:
    """Read the whole book and work out who speaks, how, and what is heard.

    Without a ``model`` a rule-based reading is used: good at quotation marks and
    'said Alice', blind to everything subtler. ``existing_cast`` is a cast carried over
    from an earlier book or an earlier run; its characters keep their ids and anything the
    user decided. ``chapters`` limits which scripts are produced, not which are read.
    """
    report = progress or NullProgress()
    style = style_of(book)
    pieces = {chapter.index: split_chapter(chapter, style) for chapter in book.chapters}
    wanted = {c.index for c in book.chapters if chapters is None or c.index in chapters}
    if model is None:
        found, scripts = read_by_rule(book, pieces, existing_cast, wanted, report)
        analysis = Analysis(cast=_cast(book, existing_cast, found), scripts=tuple(scripts))
    else:
        analysis = _read_with_model(
            book, pieces, Questions(model, cache_dir), existing_cast, wanted, report
        )
    for script in analysis.scripts:
        chapter = next(c for c in book.chapters if c.index == script.chapter)
        verify_coverage(chapter, script)
    cast = with_line_counts(analysis.cast, analysis.scripts)
    if len(wanted) == len(book.chapters):
        cast = _without_silent(cast, existing_cast)
    return analysis.model_copy(update={"cast": cast})


def with_line_counts(cast: Cast, scripts: Sequence[ChapterScript]) -> Cast:
    """Return the cast with ``line_count`` taken from ``scripts``."""
    lines = Counter(segment.speaker for script in scripts for segment in script.segments)
    counted = (c.model_copy(update={"line_count": lines[c.id]}) for c in cast.characters)
    return cast.model_copy(update={"characters": tuple(counted)})


def _read_with_model(
    book: Book,
    pieces: dict[int, list[Piece]],
    questions: Questions,
    existing: Cast | None,
    wanted: set[int],
    progress: Progress,
) -> Analysis:
    title = book.metadata.title
    index = BookIndex(book)
    reader = PeopleReader(title, index, questions, progress)
    known = [Entry.of(c) for c in _known_people(existing)]
    people = join_entries(title, [*known, *reader.read()], reader.storytellers, questions)
    noted = [entry for entry in people.entries if entry.sightings or not entry.known_id]
    found = describe_voices(title, book.metadata.language, noted, index, questions, progress)
    cast = _cast(book, existing, found)
    if cast.narrator_is is None and people.storyteller in noted:
        position = next(i for i, entry in enumerate(noted) if entry is people.storyteller)
        cast = cast.model_copy(update={"narrator_is": found[position].id})

    lines = LineReader(title, cast, index, questions)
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
    return Analysis(
        cast=lines.cast,
        scripts=tuple(scripts),
        warnings=(*reader.problems, *lines.problems, *scenes.problems),
    )


def _known_people(existing: Cast | None) -> list[Character]:
    return [c for c in existing.characters if c.id != NARRATOR_ID] if existing else []


def _cast(book: Book, existing: Cast | None, found: Sequence[Character]) -> Cast:
    """The cast so far, with the narrator first."""
    start = existing or Cast(title=book.metadata.title, series=book.metadata.series)
    characters = combine(start.characters, found)
    if not any(c.id == NARRATOR_ID for c in characters):
        narrator = Character(id=NARRATOR_ID, name="Narrator", role=CharacterRole.NARRATOR)
        characters = (narrator, *characters)
    return start.model_copy(update={"characters": characters})


def _without_silent(cast: Cast, existing: Cast | None) -> Cast:
    """Drop people who turned out not to say a word, unless the user brought them along."""
    kept_ids = {c.id for c in existing.characters} if existing else set()
    kept_ids |= {NARRATOR_ID, cast.narrator_is or NARRATOR_ID}
    kept = tuple(c for c in cast.characters if c.line_count or c.id in kept_ids)
    return cast.model_copy(update={"characters": kept})
