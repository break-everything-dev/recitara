"""The book as numbered paragraphs, and how much of it fits into one question."""

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import TypeVar

from recitara.domain.book import Book, Chapter, Paragraph, ParagraphKind

T = TypeVar("T")

_CHARS_PER_TOKEN = 3.6
"""Measured on English prose with current tokenisers it is 4 to 4.5; this errs on the safe side."""


@dataclass(frozen=True, slots=True)
class Passage:
    """A paragraph with a number that is unique in the whole book.

    A model gets one running number instead of chapter and paragraph, because one number
    is harder to get wrong.
    """

    number: int
    chapter: Chapter
    paragraph: Paragraph

    @property
    def text(self) -> str:
        """The paragraph's exact text."""
        return self.chapter.text[self.paragraph.start : self.paragraph.end]


class BookIndex:
    """Finds paragraphs by their running number."""

    def __init__(self, book: Book) -> None:
        self.passages = tuple(
            Passage(number, chapter, paragraph)
            for number, (chapter, paragraph) in enumerate(
                ((c, p) for c in book.chapters for p in c.paragraphs), start=1
            )
        )
        self._places = {(p.chapter.index, p.paragraph.index): p for p in self.passages}

    def get(self, number: int) -> Passage | None:
        """The passage with this number, or ``None`` if a model made it up."""
        return self.passages[number - 1] if 1 <= number <= len(self.passages) else None

    def passage(self, chapter: int, paragraph: int) -> Passage:
        """The passage of a paragraph known by its place in the book."""
        return self._places[chapter, paragraph]

    def at(self, chapter: Chapter, offset: int) -> Passage:
        """The passage that contains a character of a chapter."""
        return self._places[chapter.index, chapter.paragraph_at(offset).index]

    def of_chapter(self, chapter: Chapter) -> list[Passage]:
        """The passages of one chapter with words in them."""
        return [p for p in self.readable() if p.chapter.index == chapter.index]

    def readable(self) -> list[Passage]:
        """Every passage with words in it."""
        return [p for p in self.passages if p.paragraph.kind is not ParagraphKind.BREAK]

    def around(self, number: int, reach: int) -> list[Passage]:
        """The passage itself first, then its neighbours, nearest first."""
        near = self.passages[max(0, number - 1 - reach) : max(0, number + reach)]
        return sorted(near, key=lambda p: (abs(p.number - number), p.number))


def estimate_tokens(text: str) -> int:
    """Roughly how many tokens a model will count, erring on the high side."""
    return int(len(text) / _CHARS_PER_TOKEN) + 1


@dataclass(frozen=True, slots=True)
class Budget:
    """How a model's context window is shared between question and answer."""

    text_tokens: int
    answer_tokens: int


def share_context(
    context_tokens: int, instructions: str, *, most_text: int, most_answer: int
) -> Budget:
    """Give the answer up to two fifths of what the instructions leave, the text the rest.

    The upper limits apply to models with huge windows: past a point, more text at once
    makes them skip things.
    """
    free = max(1000, context_tokens - estimate_tokens(instructions) - 300)
    answer = min(most_answer, free * 2 // 5)
    return Budget(text_tokens=min(most_text, free - answer), answer_tokens=answer)


def in_chunks(
    items: Sequence[T], size: Callable[[T], int], limit: int, *, overlap: int = 0
) -> Iterable[list[T]]:
    """Group consecutive items so that each group's total ``size`` stays within ``limit``.

    An item larger than the limit gets a group of its own. ``overlap`` items are repeated
    at the start of the next group, so that nothing is read without what led up to it.
    """
    start = 0
    while start < len(items):
        end, total = start, 0
        while end < len(items) and (end == start or total + size(items[end]) <= limit):
            total += size(items[end])
            end += 1
        yield list(items[start:end])
        if end >= len(items):
            return
        start = max(end - overlap, start + 1)
