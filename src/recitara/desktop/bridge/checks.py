"""What comparing the recording with the book has found, line by line, and what to do about it."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.jobs import Job
from recitara.contract.wording.format import clock
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.document import Document
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model.listening import RUN_UP_S, check_summary
from recitara.desktop.model.report import describe_problem, lines_to_hear
from recitara.desktop.model.typeset import typeset
from recitara.domain.report import ChapterReport, ClipReport

if TYPE_CHECKING:
    from recitara.client import Client

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
@QmlUncreatable("The player has one.")
class ChecksBridge(Bridge):
    """The lines of a chapter that deserve attention. ``play`` starts it at a moment."""

    changed = Signal()

    def __init__(
        self,
        hub: Hub,
        book: OpenBook,
        play: Callable[[float], None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(hub, parent)
        self.book = book
        self._play = play
        self._index: int | None = None
        self._report: Document[ChapterReport] | None = None
        self._findings = Rows(
            ("found", "speaker", "clock", "words", "problem", "line"), key="found", parent=self
        )
        self._likes(book.cast)
        book.job_changed.connect(self._update)

    def turn_to(self, index: int | None) -> None:
        """Look at another chapter."""
        if index == self._index:
            return
        self._index = index
        if self._report:
            self._drop(self._report)
        self._report = self.book.report(index) if index is not None else None
        if self._report:
            self._needs(self._report)

    def _update(self) -> None:
        report = self._report.value if self._report else None
        self._findings.show([self._row(c) for c in lines_to_hear(report)] if report else [])
        super()._update()

    def _name(self, speaker: str) -> str:
        cast = self.book.cast.value
        characters = cast.characters if cast else ()
        return next((c.name for c in characters if c.id == speaker), "Narrator")

    def _row(self, clip: ClipReport) -> dict[str, Any]:
        return {
            "found": clip.utterance_id,
            "speaker": self._name(clip.speaker),
            "clock": clock(clip.start_s),
            "words": typeset(clip.expected),
            "problem": describe_problem(clip),
            "line": clip.segment_ids[0] if clip.segment_ids else "",
        }

    def _clip(self, clip: str) -> ClipReport | None:
        report = self._report.value if self._report else None
        return next((c for c in report.clips if c.utterance_id == clip), None) if report else None

    # ---- what was found ----

    @Property(str, notify=changed)
    def summary(self) -> str:
        """What came of it, in a sentence or two."""
        report = self._report.value if self._report else None
        return check_summary(report) if report else ""

    @Property("QVariantList", notify=changed)
    def remarks(self) -> list[str]:
        """What there is to say about the chapter as a whole."""
        report = self._report.value if self._report else None
        return list(report.remarks) if report else []

    @Property(QObject, constant=True)
    def findings(self) -> QObject:
        """The lines to hear, one row for each, as ``_row`` makes them."""
        return self._findings

    @property
    def moments(self) -> list[float]:
        """When those lines are heard, for the flags on the time line."""
        report = self._report.value if self._report else None
        return [clip.start_s for clip in lines_to_hear(report)] if report else []

    @Property(bool, notify=changed)
    def canRecord(self) -> bool:  # noqa: N802
        """Whether something can be recorded again now: one thing after the other."""
        return self.book.job is None or self.book.job.finished

    # ---- what to do about it ----

    @Slot(str)
    def hear(self, clip: str) -> None:
        """Play a line, from just before it."""
        found = self._clip(clip)
        if found:
            self._play(max(0.0, found.start_s - RUN_UP_S))

    @Slot(str)
    def accept(self, clip: str) -> None:
        """Somebody has listened, and that counts more than the check."""
        found = self._clip(clip)
        if found is None:
            return
        self._mark(clip, accepted=True)
        self.hub.notices.tell(
            f"The line of {self._name(found.speaker)} sounds fine. It will not be mentioned again.",
            "Undo",
            lambda: self._mark(clip, accepted=False),
        )

    def _mark(self, clip: str, *, accepted: bool) -> None:
        if self._report is None or self._index is None:
            return
        book, index = self.book.id, self._index

        def expect(report: ChapterReport) -> ChapterReport:
            clips = tuple(
                c.model_copy(update={"accepted": accepted}) if c.utterance_id == clip else c
                for c in report.clips
            )
            return report.model_copy(update={"clips": clips})

        self._report.change(
            lambda client, _: client.accept_line(book, index, clip, accepted=accepted),
            expect=expect,
            settle=lambda _, answer: answer,
            refused=self.hub.notices.problem,
        )

    @Slot(str)
    def recordLine(self, line: str) -> None:  # noqa: N802
        """Have one line spoken afresh. The rest of the chapter only is put together again."""
        book, index = self.book.id, self._index
        if index is None or not line:
            return

        def work(client: Client) -> Job:
            client.retake(book, index, line)
            return client.render(book, chapters=[index])

        said = "Recording this line again. You can go on listening."
        self._start(f"line {line}", work, said=said)

    @Slot()
    def recordChapter(self) -> None:  # noqa: N802
        """Have every line of the chapter spoken afresh, without using any of the old takes."""
        book, index = self.book.id, self._index
        if index is not None:
            self._start(
                "chapter",
                lambda client: client.render(book, chapters=[index], force=True),
                said="Recording this chapter again. You can go on listening.",
            )

    @Slot(str)
    def openLine(self, line: str) -> None:  # noqa: N802
        """Turn to the line in the script, to change how it is said."""
        self.hub.navigation.openPart("script", str(self._index), line)
