"""Small helpers to write test books as plain text."""

import re

from recitara.domain.book import (
    Book,
    BookMetadata,
    Chapter,
    Paragraph,
    ParagraphKind,
    SourceRef,
)


def chapter_of(text: str, *, index: int = 0) -> Chapter:
    """Blank lines separate paragraphs; ``# `` marks a heading, ``> `` verse."""
    body = ""
    paragraphs: list[Paragraph] = []
    line = 1
    for block in re.split(r"\n[ \t]*\n", text.strip("\n")):
        kind = ParagraphKind.BODY
        content = block.strip()
        if content.startswith("# "):
            kind, content = ParagraphKind.HEADING, content[2:]
        elif content.startswith("> "):
            kind = ParagraphKind.VERSE
            content = "\n".join(row.removeprefix("> ") for row in content.splitlines())
        elif re.fullmatch(r"[*\s]+", content):
            kind = ParagraphKind.BREAK
        body += "\n\n" if body else ""
        source = SourceRef(file="book.txt", line=line)
        start, body = len(body), body + content
        paragraphs.append(
            Paragraph(index=len(paragraphs), start=start, end=len(body), kind=kind, source=source)
        )
        line += block.count("\n") + 2
    return Chapter(index=index, title="", text=body, paragraphs=tuple(paragraphs))


def book_of(*chapters: str) -> Book:
    """A book from the text of its chapters."""
    return Book(
        metadata=BookMetadata(title="Test"),
        chapters=tuple(chapter_of(text, index=i) for i, text in enumerate(chapters)),
    )
