"""Shows what a chapter pattern would find, before a book is taken in."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Heading:
    """A heading the pattern finds, and its line, counted from 1."""

    line: int
    text: str


@dataclass(frozen=True)
class PatternPreview:
    """The headings in order, or why the pattern cannot be used yet."""

    error: str = ""
    matches: tuple[Heading, ...] = ()


def preview_pattern(text: str, pattern: str) -> PatternPreview:
    """Apply a pattern the way the reader of books does.

    That is: to the first line of every block of text that follows an empty line.
    """
    if not pattern.strip():
        return PatternPreview()
    try:
        expression = re.compile(pattern)
    except (re.error, OverflowError):
        return PatternPreview("This pattern is not complete yet. Check brackets and backslashes.")
    lines = re.split(r"\r\n|\r|\n", text)
    return PatternPreview(
        matches=tuple(
            Heading(number + 1, line.strip())
            for number, line in enumerate(lines)
            if line.strip()
            and (number == 0 or not lines[number - 1].strip())
            and expression.search(line.strip())
        )
    )
