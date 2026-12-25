"""The spine of the open book: its parts, what waits in them, and the work going on."""

from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.cast import CastBridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.jobs import now
from recitara.desktop.bridge.listen import ListenBridge
from recitara.desktop.bridge.make import MakeBridge
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.script import ScriptBridge
from recitara.desktop.bridge.text import TextBridge
from recitara.desktop.model.job_progress import describe_job, progress_line
from recitara.desktop.model.next_step import Section, section_of_work, section_status

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
@QmlUncreatable("The window makes one for the open book.")
class FrameBridge(Bridge):
    """What surrounds the pages of a book, and the pages themselves."""

    changed = Signal()

    def __init__(self, hub: Hub, book: str, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self.book = OpenBook(hub.link, hub.jobs, book, self)
        self._pages: dict[Section, Bridge] = {}
        self._needs(self.book.project, self.book.chapters)
        self.book.job_changed.connect(self._update)
        hub.jobs.tick.connect(self._update)
        hub.navigation.changed.connect(self._update)

    def _update(self) -> None:
        project = self.book.project.value
        if project is not None:
            self.hub.appearance.bind(project.metadata.title)
            # There is a cast as soon as one chapter has been read.
            if any(chapter.has_script for chapter in self.book.chapters.value or []):
                self._likes_once()
        super()._update()

    def _likes_once(self) -> None:
        if not self.book.cast.wanted:
            self._likes(self.book.cast)

    # ---- what the spine shows ----

    @Property(str, notify=changed)
    def title(self) -> str:
        """The title of the book."""
        project = self.book.project.value
        return project.metadata.title if project else ""

    @Property(str, notify=changed)
    def author(self) -> str:
        """Who wrote it."""
        project = self.book.project.value
        return project.metadata.author if project else ""

    @Property("QVariantList", notify=changed)
    def sections(self) -> list[dict[str, Any]]:
        """The parts of the book: ``section``, ``label``, ``status``."""
        project, chapters = self.book.project.value, self.book.chapters.value
        if project is None or chapters is None:
            return []
        cast = self.book.cast.value
        voices = len(cast.characters) if cast else None
        return [
            {
                "section": section.value,
                "label": section.label,
                "status": section_status(section, chapters, voices),
            }
            for section in Section
        ]

    @Property(bool, notify=changed)
    def working(self) -> bool:
        """Whether something is being done for this book, or waits for its turn."""
        return self.book.job is not None and not self.book.job.finished

    @Property(str, notify=changed)
    def work(self) -> str:
        """What is being done."""
        return describe_job(self.book.job) if self.book.job else ""

    @Property(str, notify=changed)
    def workLeft(self) -> str:  # noqa: N802
        """How far it is and how long it will take, as far as that is known."""
        return progress_line(self.book.job, now()) if self.book.job else ""

    @Property(float, notify=changed)
    def workShare(self) -> float:  # noqa: N802
        """How much of it is done, from 0 to 1."""
        return self.book.job.share if self.book.job else 0.0

    @Property(bool, notify=changed)
    def workUnsized(self) -> bool:  # noqa: N802
        """Whether nobody knows how much there is to do."""
        return self.book.job is not None and self.book.job.total == 0

    @Property(str, notify=changed)
    def workSection(self) -> str:  # noqa: N802
        """Where to look at it."""
        return section_of_work(self.book.job).value if self.book.job else ""

    @Slot()
    def stopWork(self) -> None:  # noqa: N802
        """Stop what is being done. What is finished is kept."""
        if self.book.job:
            self.hub.jobs.cancel(self.book.job, self.hub.notices.problem)

    # ---- its pages, each made when it is first opened ----

    @Property(TextBridge, constant=True)
    def text(self) -> Bridge:
        """The page about what is read."""
        return self._page(Section.TEXT, TextBridge)

    @Property(CastBridge, constant=True)
    def cast(self) -> Bridge:
        """The page about who speaks."""
        return self._page(Section.CAST, CastBridge)

    @Property(ScriptBridge, constant=True)
    def script(self) -> Bridge:
        """The page about who says what, and how."""
        return self._page(Section.SCRIPT, ScriptBridge)

    @Property(MakeBridge, constant=True)
    def make(self) -> Bridge:
        """The page where the recording is made."""
        return self._page(Section.MAKE, MakeBridge)

    @Property(ListenBridge, constant=True)
    def listen(self) -> Bridge:
        """The page for hearing it."""
        return self._page(Section.LISTEN, ListenBridge)

    def _page(self, section: Section, kind: type[Any]) -> Bridge:
        if section not in self._pages:
            self._pages[section] = kind(self.hub, self.book, self)
        return self._pages[section]

    def close(self) -> None:
        """Let go of the book."""
        self.hub.jobs.tick.disconnect(self._update)
        self.hub.navigation.changed.disconnect(self._update)
        self.book.close()
        self.deleteLater()
