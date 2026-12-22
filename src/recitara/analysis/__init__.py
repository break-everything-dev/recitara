"""Turns text into a cast and a script."""

from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from recitara.analysis.existing import combine
from recitara.analysis.questions import Questions
from recitara.analysis.reading import read_with_model
from recitara.analysis.recognising import recognise, with_known_ids
from recitara.analysis.rules.reading import read_by_rule
from recitara.analysis.segmentation import split_chapter, style_of
from recitara.analysis.waiting import RepeatedProgress
from recitara.domain.base import Model
from recitara.domain.book import Book
from recitara.domain.cast import NARRATOR_ID, Cast, Character, CharacterRole
from recitara.domain.script import ChapterScript, verify_coverage
from recitara.ports import AnsweredByHand, LanguageModel, NullProgress, Progress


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

    People join the cast when they have a line in the scripts produced. ``line_count`` counts
    those scripts only; whoever keeps more of them counts again with ``with_line_counts``.
    """
    report = RepeatedProgress(progress or NullProgress())
    if isinstance(model, AnsweredByHand):
        model.while_waiting = report.waits_for
    style = style_of(book)
    pieces = {chapter.index: split_chapter(chapter, style) for chapter in book.chapters}
    wanted = {c.index for c in book.chapters if chapters is None or c.index in chapters}
    start = existing_cast or Cast(title=book.metadata.title, series=book.metadata.series)
    warnings: tuple[str, ...] = ()
    if model is None:
        people, scripts = read_by_rule(book, pieces, existing_cast, wanted, report)
        found = Cast(characters=tuple(people))
    else:
        known = [c for c in start.characters if c.id != NARRATOR_ID]
        reading = read_with_model(book, pieces, Questions(model, cache_dir), known, wanted, report)
        ids = recognise(reading.cast.characters, known, reading.returned)
        found, scripts = with_known_ids(reading.cast, reading.scripts, known, ids)
        warnings = reading.warnings
    for script in scripts:
        verify_coverage(next(c for c in book.chapters if c.index == script.chapter), script)
    cast = with_line_counts(_joined(start, found, scripts), scripts)
    return Analysis(cast=cast, scripts=scripts, warnings=warnings)


def with_line_counts(cast: Cast, scripts: Sequence[ChapterScript]) -> Cast:
    """Return the cast with ``line_count`` taken from ``scripts``."""
    lines = Counter(segment.speaker for script in scripts for segment in script.segments)
    counted = (c.model_copy(update={"line_count": lines[c.id]}) for c in cast.characters)
    return cast.model_copy(update={"characters": tuple(counted)})


def _joined(start: Cast, found: Cast, scripts: Sequence[ChapterScript]) -> Cast:
    """The cast so far plus everybody who was found and says something, narrator first."""
    speakers = {segment.speaker for script in scripts for segment in script.segments}
    speakers |= {c.id for c in start.characters}
    teller = start.narrator_is or found.narrator_is
    heard = [
        c for c in found.characters if c.id != NARRATOR_ID and (c.id in speakers or c.id == teller)
    ]
    characters = combine(start.characters, heard)
    if not any(c.id == NARRATOR_ID for c in characters):
        narrator = Character(id=NARRATOR_ID, name="Narrator", role=CharacterRole.NARRATOR)
        characters = (narrator, *characters)
    return start.model_copy(update={"characters": characters, "narrator_is": teller})
