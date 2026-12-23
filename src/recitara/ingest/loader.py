"""Puts the pieces together: read, clean, find chapters, assemble."""

import re
from collections.abc import Sequence
from pathlib import Path, PurePosixPath

from recitara.contract.projects import IngestOptions
from recitara.domain.book import Book, BookMetadata, OmissionReason, SourceRef
from recitara.ingest.assemble import build_chapter, split, split_by_unit
from recitara.ingest.chapters import find_starts
from recitara.ingest.checks import doubts, skipped_warnings
from recitara.ingest.document import Document
from recitara.ingest.frontmatter import (
    remove_contents,
    remove_end_matter,
    remove_notes,
    remove_page_lists,
)
from recitara.ingest.listing import remove_listed_headings
from recitara.ingest.sources import gather, reader_for
from recitara.ingest.titlepage import byline, printed_title, remove_title_page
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
    sources, skipped = gather(paths)
    doc = Document()
    for name in skipped:
        _skip(doc, name, "not a format Recitara reads")
    for unit, source in enumerate(sources):
        report.update("read", unit, len(sources), source.name)
        part = reader_for(source).read(source.data, source.name, options)
        if not part.blocks and len(sources) > 1:
            _skip(doc, source.name, "no readable text")
        if len(sources) == 1:
            part.omissions += doc.omissions
            doc = part
        else:
            doc.extend(part, unit)
    report.update("read", len(sources), len(sources))

    remove_notes(doc)
    entries, after = remove_contents(doc)
    opening = doc.blocks[after] if after < len(doc.blocks) else None
    remove_page_lists(doc)
    entries += remove_listed_headings(doc)
    remove_end_matter(doc, options.read_footnotes)
    after = next((i for i, block in enumerate(doc.blocks) if block is opening), 0)
    if not doc.metadata.get("author"):
        doc.metadata["author"] = byline(doc.blocks)
    if not doc.metadata.get("title") and (title := printed_title(doc.blocks)):
        doc.metadata["title"] = title
    metadata = _metadata(doc, paths, options)
    if len(sources) > 1:
        # A header's title describes one file, not the collection.
        names = {unit: _file_title(source.name) for unit, source in enumerate(sources)}
        sections = split_by_unit(doc, names)
    else:
        if "gutenberg.org" in metadata.source_url:
            remove_title_page(doc, metadata.title, entries)
            after = next((i for i, block in enumerate(doc.blocks) if block is opening), 0)
        starts = find_starts(doc.blocks, entries, after, options.chapter_pattern)
        if options.chapter_pattern and not starts:
            raise RecitaraError(
                f"No line matches the chapter pattern {options.chapter_pattern!r}. Check it, "
                "or leave it empty to have chapters detected."
            )
        sections = split(doc, starts, after)
    if not sections:
        raise RecitaraError("There is no readable text in what you gave.")
    chapters = tuple(build_chapter(i, s, metadata.title) for i, s in enumerate(sections))
    omissions = sorted(doc.omissions, key=lambda item: (item[0], item[1].source.line))
    return Book(
        metadata=metadata,
        chapters=chapters,
        omissions=tuple(o for _, o in omissions),
        warnings=(*skipped_warnings(omissions), *doubts(chapters, entries)),
    )


def _skip(doc: Document, name: str, why: str) -> None:
    source = SourceRef(file=name, line=1)
    doc.omit(source, f"{name}: {why}", OmissionReason.SKIPPED_FILE)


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
