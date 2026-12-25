"""The work on a book while it is going on: what is done, how far it is, what is being said."""

from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.jobs import Job, JobKind, JobState
from recitara.contract.wording.format import capitalise, chapter_name
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.document import Document
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.jobs import now
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.model.delivery import describe_delivery
from recitara.desktop.model.job_progress import current_kind, describe_job, progress_line
from recitara.desktop.model.live_line import LiveLine, live_line
from recitara.desktop.model.typeset import typeset
from recitara.desktop.model.voice_colour import assign_colours
from recitara.ports import RecitaraError

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_NO_COLOUR = -1


@QmlElement
@QmlUncreatable("The page where the recording is made has one.")
class StudioBridge(Bridge):
    """Follows the latest job of a book."""

    changed = Signal()

    def __init__(self, hub: Hub, book: OpenBook, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self.book = book
        self._stopping = ""
        self._open: tuple[Document[Any], ...] = ()
        self._chapter: int | None = None
        self._needs(book.chapters)
        self._likes(book.cast)
        book.job_changed.connect(self._update)
        hub.jobs.tick.connect(self._update)
        self._update()

    def _update(self) -> None:
        self._turn_to(self.job.chapter if self.job and self.recording else None)
        super()._update()

    def _turn_to(self, chapter: int | None) -> None:
        """Have the text of the chapter that is being recorded, and let go of the one before."""
        if chapter == self._chapter:
            return
        self._chapter = chapter
        self._drop(*self._open)
        if chapter is None:
            self._open = ()
        else:
            self._open = (self.book.chapter(chapter), self.book.script(chapter))
            self._likes(*self._open)

    # ---- the job ----

    @property
    def job(self) -> Job | None:
        """The work that is going on, or waits for its turn."""
        return self.book.job if self.book.job and not self.book.job.finished else None

    @Property(bool, notify=changed)
    def working(self) -> bool:
        """Whether there is any."""
        return self.job is not None

    @Property(bool, notify=changed)
    def recording(self) -> bool:
        """Whether voices are being recorded right now."""
        job = self.job
        return (
            job is not None
            and job.state is JobState.RUNNING
            and current_kind(job) is JobKind.RENDER
        )

    @property
    def live(self) -> int | None:
        """Index of the chapter that is being recorded."""
        return self.job.chapter if self.job and self.recording else None

    @Property(str, notify=changed)
    def title(self) -> str:
        """What is being done."""
        return describe_job(self.job) if self.job else ""

    @Property(str, notify=changed)
    def step(self) -> str:
        """Which of several steps this is."""
        step = self.job.step if self.job else None
        return f"Step {step.number} of {step.of}" if step and step.of > 1 else ""

    @Property(str, notify=changed)
    def detail(self) -> str:
        """The chapter, or whatever else the work has to say about where it is."""
        if self.job is None:
            return ""
        chapters = self.book.chapters.value or []
        chapter = next((c for c in chapters if c.index == self.live), None)
        return chapter_name(chapter.title, chapter.index) if chapter else self.job.message

    @Property(str, notify=changed)
    def progress(self) -> str:
        """How far it is and how long it will take, as far as that is known."""
        return progress_line(self.job, now()) if self.job else ""

    @Property(float, notify=changed)
    def share(self) -> float:
        """How much of it is done, from 0 to 1."""
        return self.job.share if self.job else 0.0

    @Property(bool, notify=changed)
    def unsized(self) -> bool:
        """Whether nobody knows how much there is to do."""
        return self.job is not None and (self.job.total == 0 or self.job.state is JobState.QUEUED)

    @Property(bool, notify=changed)
    def asks(self) -> bool:
        """Whether the work waits for an answer that is given on another page."""
        return self.job is not None and self.job.question is not None

    @Property(bool, notify=changed)
    def stopping(self) -> bool:
        """Whether it has been told to stop, and will at its next step."""
        return self.job is not None and self.job.id == self._stopping

    @Slot()
    def stop(self) -> None:
        """Stop it. What is finished is kept."""

        def refused(error: RecitaraError) -> None:
            self._stopping = ""
            self.hub.notices.problem(error)
            self.changed.emit()

        if self.job:
            self._stopping = self.job.id
            self.hub.jobs.cancel(self.job, refused)
            self.changed.emit()

    # ---- the line ----

    def _line(self) -> LiveLine | None:
        if self.job is None or self._chapter is None:
            return None
        chapter, script = self.book.chapter(self._chapter), self.book.script(self._chapter)
        return live_line(self.job.line, chapter.value, script.value)

    @Property("QVariantMap", notify=changed)
    def line(self) -> dict[str, Any]:
        """What is being said: ``words``, ``speaker``, ``how``, and the ``hue`` of the voice."""
        line = self._line()
        if line is None:
            waiting = self.job.message if self.job else ""
            return {
                "words": "",
                "speaker": capitalise(waiting or "Getting the voices ready"),
                "how": "",
                "hue": _NO_COLOUR,
            }
        cast = self.book.cast.value
        characters = cast.characters if cast else ()
        segment = line.segment
        speaker = next((c for c in characters if segment and c.id == segment.speaker), None)
        pen = assign_colours(characters).get(speaker.id) if speaker else None
        return {
            "words": typeset(line.text),
            "speaker": speaker.name if speaker else "Narrator",
            "how": describe_delivery(segment.delivery) if segment else "",
            "hue": pen.hue if pen else _NO_COLOUR,
        }
