"""Puts the pieces together: read, clean, find chapters, assemble."""

import re
from collections.abc import Sequence
from pathlib import Path, PurePosixPath

from recitara.domain.book import Book, BookMetadata
from recitara.ingest.assemble import build_chapter, split, split_by_unit
from recitara.ingest.chapters import find_starts
from recitara.ingest.document import Document
from recitara.ingest.frontmatter import remove_contents, remove_notes, remove_page_lists
from recitara.ingest.options import IngestOptions
from recitara.ingest.sources import gather, reader_for
from recitara.ports import NullProgress, Progress, RecitaraError

_LANGUAGES = {
    "english": "en",
    "french": "fr",
    "german": "de",
    "spanish": "es",
    "italian": "it",
    "portuguese": "pt",
    "dutch": "nl",
    "latin": "la",
    "russian": "ru",
    "chinese": "zh",
    "japanese": "ja",
}


def load_book(
    paths: Sequence[Path],
    *,
    options: IngestOptions | None = None,
    progress: Progress | None = None,
) -> Book:
    """Read one file, several files (one per chapter) or a folder into a ``Book``."""
    options = options or IngestOptions()
    report = progress or NullProgress()
    _check_pattern(options.chapter_pattern)
    sources = gather(paths)
    doc = Document()
    for unit, source in enumerate(sources):
        report.update("read", unit, len(sources), source.name)
        part = reader_for(source).read(source.data, source.name, options)
        if len(sources) == 1:
            doc = part
        else:
            doc.extend(part, unit)
    report.update("read", len(sources), len(sources))

    remove_notes(doc)
    remove_page_lists(doc)
    entries, after = remove_contents(doc)
    metadata = _metadata(doc, paths, options)
    if len(sources) > 1:
        # A header's title describes one file, not the collection.
        names = {unit: _file_title(source.name) for unit, source in enumerate(sources)}
        sections = split_by_unit(doc, names)
    else:
        sections = split(doc, find_starts(doc.blocks, entries, after, options.chapter_pattern))
    if not sections:
        raise RecitaraError("There is no readable text in what you gave.")
    chapters = tuple(build_chapter(i, s, metadata.title) for i, s in enumerate(sections))
    omissions = sorted(doc.omissions, key=lambda item: (item[0], item[1].source.line))
    return Book(metadata=metadata, chapters=chapters, omissions=tuple(o for _, o in omissions))


def _check_pattern(pattern: str) -> None:
    try:
        re.compile(pattern)
    except re.error as error:
        raise RecitaraError(f"The chapter pattern is not a valid expression: {error}.") from error


def _file_title(name: str) -> str:
    stem = PurePosixPath(name).stem
    words = re.sub(r"^\d+[\s._-]+(?=\D)", "", stem)
    return " ".join(words.replace("_", " ").split()) or stem


def _metadata(doc: Document, paths: Sequence[Path], options: IngestOptions) -> BookMetadata:
    found = {k: v for k, v in doc.metadata.items() if k in BookMetadata.model_fields}
    language = found.get("language", "en").split(",")[0].strip()
    found["language"] = _LANGUAGES.get(language.lower(), language.lower()[:2] or "en")
    if len(paths) > 1:
        found.pop("title", None)
        fallback = paths[0].resolve().parent.name
    else:
        fallback = paths[0].stem if paths[0].is_file() else paths[0].resolve().name
    found["title"] = options.title or found.get("title") or _file_title(fallback)
    if options.author:
        found["author"] = options.author
    return BookMetadata(**found)
