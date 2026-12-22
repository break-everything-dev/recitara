"""The verbatim promise, tested at its root."""

import pytest

from recitara.domain.book import Chapter, Paragraph, ParagraphKind, SourceRef
from recitara.domain.script import (
    ChapterScript,
    CoverageError,
    Segment,
    SegmentKind,
    verify_coverage,
)

TEXT = "One.\n\n“Two,” said she.\n\n* * *\n\nThree."
SOURCE = SourceRef(file="book.txt", line=1)


def chapter() -> Chapter:
    return Chapter(
        index=0,
        title="One",
        text=TEXT,
        paragraphs=(
            Paragraph(index=0, start=0, end=4, source=SOURCE),
            Paragraph(index=1, start=6, end=22, source=SOURCE),
            Paragraph(index=2, start=24, end=29, kind=ParagraphKind.BREAK, source=SOURCE),
            Paragraph(index=3, start=31, end=37, source=SOURCE),
        ),
    )


def segment(number: int, start: int, end: int) -> Segment:
    return Segment(id=f"s{number}", start=start, end=end, paragraph=0, kind=SegmentKind.NARRATION)


def script(*spans: tuple[int, int]) -> ChapterScript:
    return ChapterScript(
        chapter=0, segments=tuple(segment(i, a, b) for i, (a, b) in enumerate(spans))
    )


def test_accepts_full_coverage_and_ignores_scene_breaks() -> None:
    verify_coverage(chapter(), script((0, 4), (6, 12), (13, 22), (31, 37)))


@pytest.mark.parametrize(
    ("spans", "message"),
    [
        (((0, 4), (6, 12), (31, 37)), "is not spoken: 'said she.'"),
        (((0, 4), (6, 22), (31, 36)), "is not spoken: '.'"),
        (((0, 4), (3, 22), (31, 37)), "repeats text"),
        (((0, 4), (6, 22), (31, 99)), "past the end"),
        (((0, 4), (6, 6), (6, 22), (31, 37)), "is empty"),
    ],
)
def test_rejects_anything_dropped_repeated_or_invented(
    spans: tuple[tuple[int, int], ...], message: str
) -> None:
    with pytest.raises(CoverageError, match=message):
        verify_coverage(chapter(), script(*spans))


def test_rejects_script_for_another_chapter() -> None:
    with pytest.raises(CoverageError, match="chapter 3"):
        verify_coverage(chapter(), ChapterScript(chapter=3, segments=()))
