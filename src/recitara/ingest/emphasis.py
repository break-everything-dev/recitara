"""Removing inline markup from a paragraph and remembering what it emphasised."""

import re

# Longest markers first, so that ``**`` is not read as two ``*``.
GUTENBERG = (
    re.compile(r"(?<![^\W_])(_)(?=\S)([^_]+?)(?<=\S)_(?![^\W_])"),
    re.compile(r"(?<![\w=])(=)(?=[^\s=])([^=]+?)(?<=[^\s=])=(?![\w=])"),
)
MARKDOWN = (
    re.compile(r"(?<![\\*])(\*\*)(?=[^\s*])(.+?)(?<=[^\s*\\])\*\*", re.S),
    re.compile(r"(?<![\w\\])(__)(?=\S)(.+?)(?<=\S)__(?!\w)", re.S),
    re.compile(r"(?<![\\*])(\*)(?=[^\s*])([^*]+?)(?<=[^\s*\\])\*(?!\*)"),
    re.compile(r"(?<![\w\\])(_)(?=\S)([^_]+?)(?<=\S)_(?!\w)"),
)


def strip_markup(
    text: str, patterns: tuple[re.Pattern[str], ...]
) -> tuple[str, list[tuple[int, int]]]:
    """Return ``text`` without the markers, and the spans they enclosed."""
    spans: list[tuple[int, int]] = []
    for pattern in patterns:
        while match := pattern.search(text):
            width = len(match[1])
            start, end = match.start(), match.end()
            inner = match[2]
            text = text[:start] + inner + text[end:]
            spans = [(_shift(a, start, end, width), _shift(b, start, end, width)) for a, b in spans]
            spans.append((start, start + len(inner)))
    return text, sorted(spans)


def _shift(offset: int, start: int, end: int, width: int) -> int:
    """Where ``offset`` lands once the markers at ``start`` and ``end`` are removed."""
    if offset >= end:
        return offset - 2 * width
    if offset > start:
        return max(start, offset - width)
    return offset


def carry_across_blocks(texts: list[str], spans: list[list[tuple[int, int]]]) -> None:
    """Pair a ``_`` opening one paragraph with the ``_`` closing a later one, in place."""
    opening: int | None = None
    for i, text in enumerate(texts):
        if text.count("_") != 1:
            continue
        if text.startswith("_"):
            opening = i
        elif opening is not None and i - opening <= 20 and text.rstrip("\"'”’").endswith("_"):
            for j in range(opening, i + 1):
                at = texts[j].index("_") if j in (opening, i) else len(texts[j])
                texts[j] = texts[j].replace("_", "")
                start, end = (0, at) if j == i else (0, len(texts[j]))
                shifted = [(a - (a > at), b - (b > at)) for a, b in spans[j]]
                spans[j] = sorted([*shifted, (start, end)])
            opening = None
