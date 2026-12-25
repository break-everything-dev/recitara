"""Where a book stands, and what would move it forward."""

from collections.abc import Iterable, Sequence
from enum import StrEnum
from typing import NamedTuple

from recitara.contract.jobs import Job, JobKind
from recitara.contract.projects import ChapterInfo, ProjectSummary
from recitara.contract.wording.format import count, length


class Section(StrEnum):
    """The parts of a book, in the order of its spine."""

    TEXT = "text"
    CAST = "cast"
    SCRIPT = "script"
    MAKE = "make"
    LISTEN = "listen"

    @property
    def label(self) -> str:
        """The word on the index tab."""
        return self.value.capitalize()


class NextStep(NamedTuple):
    """What is true now, what the button does, and where that leads."""

    section: Section
    status: str
    action: str
    progress: int
    """Finished steps out of four, for the small gauge."""


def next_step(book: ProjectSummary) -> NextStep:
    """Return the one thing to do next for a book."""
    stages = book.stages
    begun = stages.rendered.done or stages.rendered.pending
    # A chapter that was tried first can be heard before the others have been read.
    chapters = book.chapters - book.left_out
    recorded = chapters - len(stages.rendered.pending) if begun else 0
    if not stages.analysed.done and not recorded:
        status = f"{count(chapters, 'chapter')}, not read yet"
        return NextStep(Section.TEXT, status, "Check the text", 1)
    if stages.rendered.done:
        long = f", {length(book.duration_s)}" if book.duration_s else ""
        return NextStep(Section.LISTEN, f"Ready to hear{long}", "Listen", 4)
    if recorded > 0:
        status = f"{recorded} of {count(chapters, 'chapter')} recorded"
        return NextStep(Section.MAKE, status, "Record the rest", 3)
    if book.lines_to_check:
        status = f"{count(book.lines_to_check, 'line')} to check"
        return NextStep(Section.SCRIPT, status, "Check the script", 2)
    return NextStep(Section.CAST, "The cast is ready", "Meet the cast", 2)


def section_of_work(job: Job) -> Section:
    """Return where to look at a job: reading is watched on the Text page, all else under Make."""
    kind = job.step.kind if job.step else job.kind
    return Section.TEXT if kind is JobKind.ANALYSE else Section.MAKE


def section_status(section: Section, chapters: Sequence[ChapterInfo], voices: int | None) -> str:
    """Say what is worth knowing about a part of the book before it is opened."""
    included = [c for c in chapters if not c.excluded]
    recorded = sum(c.has_audio for c in included)
    match section:
        case Section.TEXT:
            return count(len(included), "chapter")
        case Section.CAST:
            return "after the first reading" if voices is None else count(voices, "voice")
        case Section.SCRIPT:
            read = sum(c.has_script for c in included)
            if not read:
                return "after the first reading"
            if lines := sum(c.lines_to_check for c in included):
                return f"{count(lines, 'line')} to check"
            return (
                "nothing to check" if read == len(included) else f"{read} of {len(included)} read"
            )
        case Section.MAKE:
            return f"{recorded} of {len(included)} recorded" if recorded else "not recorded yet"
        case Section.LISTEN:
            if not recorded:
                return "after recording"
            lines = _lines_to_hear(included)
            if lines:
                return f"{count(lines, 'line')} to hear"
            return length(sum(c.duration_s or 0 for c in included))


def _lines_to_hear(chapters: Iterable[ChapterInfo]) -> int:
    return sum(c.checks.warnings + c.checks.failed for c in chapters if c.checks)
