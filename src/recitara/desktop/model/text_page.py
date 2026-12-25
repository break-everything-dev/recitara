"""What the Text page says: what will be read, what was read, and by whom."""

from collections.abc import Iterable, Sequence

from recitara.contract.jobs import Job, JobKind, JobState
from recitara.contract.projects import AnalysisRecord, ChapterInfo
from recitara.contract.wording.format import (
    chapter_name,
    count,
    estimated_length,
    join,
    length,
    number,
)
from recitara.desktop.model.job_progress import current_kind
from recitara.domain.book import Omission


def _included(chapters: Iterable[ChapterInfo]) -> list[ChapterInfo]:
    return [chapter for chapter in chapters if not chapter.excluded]


def promise(chapters: Sequence[ChapterInfo]) -> str:
    """Say what the user can rely on."""
    included = _included(chapters)
    if not included:
        return "No chapter will be read. Tick those you want to hear."
    return (
        f"Every word of {count(len(included), 'chapter')} will be read, exactly as it is written."
    )


def listening(chapters: Sequence[ChapterInfo]) -> str:
    """Return "8,200 words, about 53 min of listening."."""
    words = sum(chapter.words for chapter in _included(chapters))
    if not words:
        return ""
    return f"{count(words, 'word')}, about {length(estimated_length(words))} of listening."


def chapter_length(chapter: ChapterInfo) -> str:
    """Return how long a chapter takes, or that it is not read."""
    return "left out" if chapter.excluded else length(estimated_length(chapter.words))


def place_of(omission: Omission) -> str:
    """Say where in the file a passage stands."""
    source = omission.source
    return f"page {number(source.page)}" if source.page else f"line {number(source.line)}"


def passed_over(files: Sequence[str]) -> str:
    """Name the files that came along but are not books."""
    if not files:
        return ""
    return (
        f"{count(len(files), 'file')} came along but cannot be read as a book: {join(list(files))}."
    )


def read_so_far(chapters: Sequence[ChapterInfo]) -> str:
    """Return "1 of 7 chapters has been read so far.", if it is some but not all."""
    included = _included(chapters)
    read = sum(chapter.has_script for chapter in included)
    if read in {0, len(included)}:
        return ""
    verb = "has" if read == 1 else "have"
    return f"{read} of {count(len(included), 'chapter')} {verb} been read so far."


def who_read(analysis: AnalysisRecord | None) -> str:
    """Say who found out who speaks."""
    if analysis is None or not analysis.model:
        return "It was read by rules, without AI."
    name = analysis.model.partition(":")[2] or analysis.model
    return f"{name} worked out who speaks, and how."


def reading_of(job: Job | None) -> Job | None:
    """Return the job if it reads the book, be it by itself or on the way to the audiobook."""
    if job is None or (job.finished and job.kind is not JobKind.ANALYSE):
        return None
    return job if current_kind(job) is JobKind.ANALYSE else None


def reading_detail(job: Job, chapters: Sequence[ChapterInfo]) -> str:
    """Say what of the book is being read now."""
    if job.question:
        return f"Question {job.question.number}"
    chapter = next((c for c in chapters if c.index == job.chapter), None)
    return chapter_name(chapter.title, chapter.index) if chapter else job.message


def stopped_because(job: Job | None) -> str:
    """Return why the last reading failed, if it did."""
    return job.error if job is not None and job.state is JobState.FAILED else ""


def question_length(text: str) -> str:
    """Return "Read it first, 1,240 words"."""
    return f"Read it first, {count(len(text.split()), 'word')}"
