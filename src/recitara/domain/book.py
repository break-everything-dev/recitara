"""The book as text: chapters, paragraphs and where each came from.

``Chapter.text`` is the canonical text. Everything downstream points into it with
character offsets and nothing downstream may change it. That is how "unabridged and
verbatim" is guaranteed by construction rather than by good intentions.
"""

from enum import StrEnum
from typing import Self

from pydantic import Field, model_validator

from recitara.domain.base import Model


class SourceRef(Model):
    """A place in the file the user gave us, for a human who wants to go and look."""

    file: str
    line: int = Field(ge=1, description="1-based line in the source file")
    page: int | None = Field(default=None, ge=1, description="1-based page, for paged formats")


class Span(Model):
    """A half-open range ``[start, end)`` of characters in one chapter's text."""

    chapter: int = Field(ge=0)
    start: int = Field(ge=0)
    end: int = Field(ge=0)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.end < self.start:
            raise ValueError("span ends before it starts")
        return self


class ParagraphKind(StrEnum):
    """What a paragraph is, which decides how it is paced."""

    HEADING = "heading"
    BODY = "body"
    VERSE = "verse"
    LETTER = "letter"
    BREAK = "break"
    """A scene break such as ``* * *``. Never spoken; becomes a pause."""


class Paragraph(Model):
    """A paragraph, as offsets into its chapter's text."""

    index: int = Field(ge=0)
    start: int = Field(ge=0)
    end: int = Field(ge=0)
    kind: ParagraphKind = ParagraphKind.BODY
    source: SourceRef


class Emphasis(Model):
    """Italic or bold text. The markup is stripped from the text and remembered here."""

    start: int = Field(ge=0)
    end: int = Field(ge=0)


class Chapter(Model):
    """One chapter. ``text`` holds its heading too, because the heading is read aloud."""

    index: int = Field(ge=0)
    title: str
    text: str
    paragraphs: tuple[Paragraph, ...]
    emphasis: tuple[Emphasis, ...] = ()

    def slice(self, start: int, end: int) -> str:
        """Return the exact characters in ``[start, end)``."""
        return self.text[start:end]

    def paragraph_at(self, offset: int) -> Paragraph:
        """Return the paragraph that contains ``offset``, or the nearest one before it."""
        found = self.paragraphs[0]
        for paragraph in self.paragraphs:
            if paragraph.start > offset:
                break
            found = paragraph
        return found


class OmissionReason(StrEnum):
    """Why some source text is not part of the reading."""

    LICENCE_BOILERPLATE = "licence_boilerplate"
    TABLE_OF_CONTENTS = "table_of_contents"
    ILLUSTRATION = "illustration"
    PAGE_NUMBER = "page_number"
    FOOTNOTE = "footnote"
    MARKUP = "markup"
    TITLE_PAGE = "title_page"
    SKIPPED_FILE = "skipped_file"
    TRANSCRIBER_NOTE = "transcriber_note"
    EXCLUDED_BY_USER = "excluded_by_user"


class Omission(Model):
    """Source text that will not be read. Reported to the user, never silent."""

    source: SourceRef
    text: str
    reason: OmissionReason


class BookMetadata(Model):
    """What goes on the spine and into the audio tags."""

    title: str
    author: str = ""
    language: str = "en"
    year: str = ""
    series: str = ""
    series_index: str = ""
    translator: str = ""
    description: str = ""
    source_url: str = ""


class Book(Model):
    """A whole book, ready to be read."""

    metadata: BookMetadata
    chapters: tuple[Chapter, ...]
    omissions: tuple[Omission, ...] = ()
    warnings: tuple[str, ...] = ()
    """Doubts about how the book was read, as sentences for the user."""

    @property
    def word_count(self) -> int:
        """Number of whitespace-separated words across all chapters."""
        return sum(len(chapter.text.split()) for chapter in self.chapters)
