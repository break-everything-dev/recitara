"""The book whose pages are open: everything the service knows about it, kept up to date."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar

from PySide6.QtCore import QObject, Signal

from recitara.contract.downloads import Announcement
from recitara.contract.events import News
from recitara.contract.jobs import Job
from recitara.contract.projects import ChapterInfo, OutputFile, ProjectDetail, TimelineEntry
from recitara.contract.words import WordInfo
from recitara.desktop.bridge.document import Document
from recitara.desktop.bridge.jobs import Jobs
from recitara.desktop.bridge.link import Link
from recitara.domain.book import Chapter, Omission
from recitara.domain.cast import Cast
from recitara.domain.report import ChapterReport
from recitara.domain.script import ChapterScript

if TYPE_CHECKING:
    from recitara.client import Client, Versioned

T = TypeVar("T")


class OpenBook(QObject):
    """One ``Document`` for everything a page may show.

    A document is read when somebody first ``want``s it, and again whenever the service says
    that the book has changed, be it by us, by the command line or by a job.
    """

    job_changed = Signal()

    def __init__(self, link: Link, jobs: Jobs, book: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.id = book
        self._link = link
        self._jobs = jobs
        self._documents: dict[str, Document[Any]] = {}
        self._changed_at: object = None
        self.job: Job | None = jobs.latest(book)
        self.project: Document[ProjectDetail] = self._document("project", lambda c: c.project(book))
        self.chapters: Document[list[ChapterInfo]] = self._document(
            "chapters", lambda c: c.chapters(book)
        )
        self.cast: Document[Cast] = self._document("cast", lambda c: c.cast(book))
        self.omissions: Document[list[Omission]] = self._document(
            "omissions", lambda c: c.omissions(book)
        )
        self.words: Document[list[WordInfo]] = self._document("words", lambda c: c.words(book))
        self.coming: Document[Announcement] = self._document(
            "downloads", lambda c: c.will_fetch(book)
        )
        self.coming_again: Document[Announcement] = self._document(
            "downloads again", lambda c: c.will_fetch(book, force=True)
        )
        self.output: Document[list[OutputFile]] = self._document("output", lambda c: c.output(book))
        jobs.changed.connect(self._job_changed)
        link.news.connect(self._hear)

    def chapter(self, index: int) -> Document[Chapter]:
        """The text of a chapter."""
        return self._document(f"chapter {index}", lambda c: c.chapter(self.id, index))

    def script(self, index: int) -> Document[ChapterScript]:
        """Who says what in a chapter, and how."""
        return self._document(f"script {index}", lambda c: c.script(self.id, index))

    def report(self, index: int) -> Document[ChapterReport]:
        """What the check of a recorded chapter found."""
        return self._document(f"report {index}", lambda c: c.report(self.id, index))

    def timeline(self, index: int) -> Document[list[TimelineEntry]]:
        """When each line of a recorded chapter is heard."""
        return self._document(f"timeline {index}", lambda c: c.timeline(self.id, index))

    def _document(self, name: str, read: Callable[[Client], T | Versioned[T]]) -> Document[T]:
        if name not in self._documents:
            made: Document[T] = Document(self._link, f"{self.id} {name}", read, self)
            self._documents[name] = made
        return self._documents[name]

    def refresh(self) -> None:
        """Read everything afresh that somebody looks at."""
        for document in self._documents.values():
            document.refresh_if_wanted()

    def _hear(self, news: News) -> None:
        if news.complete:
            # We may have missed something while there was no service.
            if self._changed_at is not None and news.projects.get(self.id) != self._changed_at:
                self.refresh()
            self._changed_at = news.projects.get(self.id)
        elif self.id in news.projects and news.projects[self.id] is not None:
            self._changed_at = news.projects[self.id]
            self.refresh()

    def _job_changed(self, subject: str) -> None:
        if subject != self.id:
            return
        before, self.job = self.job, self._jobs.latest(self.id)
        self.job_changed.emit()
        if before is None or self.job is None or before.id != self.job.id:
            return
        if self.job.finished and not before.finished:
            self.refresh()
        elif self.job.chapter != before.chapter:
            self.chapters.refresh_if_wanted()

    def close(self) -> None:
        """Stop listening. The pages are gone."""
        self._jobs.changed.disconnect(self._job_changed)
        self._link.news.disconnect(self._hear)
        self.deleteLater()
