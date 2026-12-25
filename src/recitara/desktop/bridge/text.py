"""The page about what is read and what is left out."""

from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.projects import ChapterInfo
from recitara.contract.requests import ChapterPatch
from recitara.contract.wording.format import chapter_name, count, number
from recitara.contract.wording.omissions import REASONS, group_omissions
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.book_details import BookDetailsBridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.reading import ReadingBridge
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model import text_page as says
from recitara.domain.book import OmissionReason

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_CHAPTER = ("chapter", "name", "title", "words", "length", "included", "scripted")


@QmlElement
@QmlUncreatable("The frame of the book makes it.")
class TextBridge(Bridge):
    """The table of contents, what is not read aloud, and the first reading."""

    changed = Signal()

    def __init__(self, hub: Hub, book: OpenBook, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self.book = book
        self._chapters = Rows(_CHAPTER, key="chapter", parent=self)
        self._reading = ReadingBridge(hub, book, self)
        self._details = BookDetailsBridge(hub, book, self)
        self._needs(book.project, book.chapters)
        self._likes(book.omissions)

    def _update(self) -> None:
        self._chapters.show([_row(chapter) for chapter in self.book.chapters.value or []])
        super()._update()

    @Property(ReadingBridge, constant=True)
    def reading(self) -> ReadingBridge:
        """The first reading: who speaks, and how."""
        return self._reading

    @Property(BookDetailsBridge, constant=True)
    def details(self) -> BookDetailsBridge:
        """Title, author and cover."""
        return self._details

    # ---- what is read ----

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
    def doubts(self) -> list[str]:
        """What somebody should look at, because it may have been read wrongly from the file."""
        project = self.book.project.value
        return list(project.warnings) if project else []

    @Property(QObject, constant=True)
    def chapters(self) -> QObject:
        """The table of contents."""
        return self._chapters

    @Property(str, notify=changed)
    def promise(self) -> str:
        """What will be read, and that nothing of it is changed."""
        return says.promise(self.book.chapters.value or [])

    @Property(str, notify=changed)
    def listening(self) -> str:
        """How much that is."""
        return says.listening(self.book.chapters.value or [])

    @Slot(int, str)
    def rename(self, chapter: int, title: str) -> None:
        """Give a chapter another title."""
        before = next((c for c in self.book.chapters.value or [] if c.index == chapter), None)
        if before and title.strip() and title.strip() != before.title:
            self._change(chapter, title=title.strip())

    @Slot(int, bool)
    def include(self, chapter: int, included: bool) -> None:
        """Read a chapter aloud, or leave it out."""
        self._change(chapter, excluded=not included)

    def _change(self, index: int, **changes: str | bool) -> None:
        patch = ChapterPatch.model_validate(changes)

        def swap(chapters: list[ChapterInfo], new: ChapterInfo) -> list[ChapterInfo]:
            return [new if chapter.index == index else chapter for chapter in chapters]

        def expect(chapters: list[ChapterInfo]) -> list[ChapterInfo]:
            now = next((c for c in chapters if c.index == index), None)
            return swap(chapters, now.model_copy(update=changes)) if now else chapters

        self.book.chapters.change(
            lambda client, _: client.update_chapter(self.book.id, index, patch),
            expect=expect,
            settle=swap,
            refused=self.hub.notices.problem,
        )

    # ---- what is left out ----

    @Property(bool, notify=changed)
    def omissionsKnown(self) -> bool:  # noqa: N802
        """Whether the list of what is left out has arrived."""
        return self.book.omissions.value is not None

    @Property(str, notify=changed)
    def omissionsProblem(self) -> str:  # noqa: N802
        """Why it has not."""
        document = self.book.omissions
        return str(document.problem) if document.value is None and document.problem else ""

    @Property("QVariantList", notify=changed)
    def omissions(self) -> list[dict[str, str]]:
        """What is not read aloud, by ``reason``; ``passages`` has the exact words."""
        return [
            {
                "reason": reason.value,
                "title": REASONS[reason].title,
                "why": REASONS[reason].why,
                "count": number(len(group)),
                "told": f"{REASONS[reason].title}, {count(len(group), 'passage')}",
            }
            for reason, group in group_omissions(self.book.omissions.value or [])
        ]

    @Slot(str, result="QVariantList")
    def passages(self, reason: str) -> list[dict[str, str]]:
        """Return the words that were left out for a reason, and where they stand."""
        known = self.book.omissions.value or []
        return [
            {"place": says.place_of(omission), "text": omission.text}
            for omission in known
            if omission.reason is OmissionReason(reason)
        ]

    @Property(str, notify=changed)
    def passedOver(self) -> str:  # noqa: N802
        """Files that came along but are not books."""
        project = self.book.project.value
        return says.passed_over(project.passed_over) if project else ""


def _row(chapter: ChapterInfo) -> dict[str, Any]:
    return {
        "chapter": chapter.index,
        "name": chapter_name(chapter.title, chapter.index),
        "title": chapter.title,
        "words": count(chapter.words, "word"),
        "length": says.chapter_length(chapter),
        "included": not chapter.excluded,
        "scripted": chapter.has_script and not chapter.excluded,
    }
