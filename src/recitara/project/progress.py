"""Turns the progress of single chapters into the progress of the whole job."""

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from recitara.contract.jobs import JobKind
from recitara.domain.book import Chapter
from recitara.ports import Progress


@runtime_checkable
class Follower(Protocol):
    """A ``Progress`` that also wants to know which line is being spoken."""

    def now_at(self, chapter: int, line: str) -> None:
        """Take note of the chapter's index and of what its worker last said."""
        ...


@runtime_checkable
class Stepper(Protocol):
    """A ``Progress`` that also wants to know which part of a longer job begins."""

    def begins(self, kind: JobKind, number: int, of: int) -> None:
        """Take note. What needs the whole machine may have to wait here for its turn."""
        ...


class ChapterProgress:
    """Weighs chapters by their length, so the bar moves at an even speed."""

    def __init__(self, progress: Progress, chapters: Sequence[Chapter], stage: str) -> None:
        self._progress = progress
        self._stage = stage
        self._weights = {c.index: max(1, len(c.text)) for c in chapters}
        self._total = sum(self._weights.values()) or 1
        self._before = 0
        self._started = 0

    def start(self, chapter: Chapter) -> Progress:
        """Begin the next chapter and return what its worker reports to."""
        self._started += 1
        label = f"Chapter {self._started} of {len(self._weights)} · {chapter.title}"
        step = _Step(self, chapter.index, self._before, self._weights[chapter.index], label)
        self._before += self._weights[chapter.index]
        step.update("", 0, 1)
        return step

    def finish(self) -> None:
        """Report that everything is done."""
        self._progress.update(self._stage, self._total, self._total)

    def report(self, chapter: int, line: str, done: float, message: str) -> None:
        """Pass on the overall position."""
        if isinstance(self._progress, Follower):
            self._progress.now_at(chapter, line)
        self._progress.update(self._stage, round(done), self._total, message)


class _Step:
    """The progress of one chapter."""

    def __init__(
        self, whole: ChapterProgress, chapter: int, before: int, weight: int, label: str
    ) -> None:
        self._whole = whole
        self._chapter = chapter
        self._before = before
        self._weight = weight
        self._label = label
        self._furthest = 0.0

    def update(self, stage: str, done: int, total: int, message: str = "") -> None:
        # Stages inside a chapter each count from zero; the bar must not jump back.
        self._furthest = max(self._furthest, min(1.0, done / total) if total else 0.0)
        detail = message or (f"{stage} {done}/{total}" if stage else "")
        text = f"{self._label} · {detail}" if detail else self._label
        overall = self._before + self._weight * self._furthest
        self._whole.report(self._chapter, message, overall, text)
