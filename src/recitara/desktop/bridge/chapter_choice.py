"""Some chapters instead of all, for ``parts/ChaptersDialog.qml``. Text and Make have one."""

from collections.abc import Callable

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.editing.chapters import chapters_meant, in_ranges
from recitara.contract.errors import InvalidChangeError
from recitara.contract.projects import ChapterInfo
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model import chapter_choice as says
from recitara.desktop.model.making import fetched_in_short

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
@QmlUncreatable("A page with a ChaptersDialog makes one.")
class ChapterChoice(Bridge):
    """Chapters with a tick, and the same as somebody writes them: "1-3, 7".

    ``read`` and ``make`` hear of the indexes once somebody presses the button; ``make`` also,
    whether to record afresh what is finished. A page that only reads has no ``make``.
    """

    changed = Signal()

    def __init__(
        self,
        hub: Hub,
        book: OpenBook,
        read: Callable[[list[int]], None],
        make: Callable[[list[int], bool], None] | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(hub, parent)
        self.book = book
        self._read, self._make = read, make
        self._chosen: set[int] = set()
        self._typed = ""
        self._error = ""
        self._again = False
        self._rows = Rows(("chapter", "name", "note", "on"), key="chapter", parent=self)
        self._needs(book.chapters)
        book.coming_again.changed.connect(self._update)

    def _update(self) -> None:
        self._rows.show(
            [
                {
                    "chapter": c.index,
                    "name": says.numbered(c),
                    "note": says.note_on(c, reading=self.onlyReads),
                    "on": c.index in self._chosen,
                }
                for c in self._chapters
            ]
        )
        super()._update()

    @property
    def _chapters(self) -> list[ChapterInfo]:
        return [c for c in self.book.chapters.value or [] if not c.excluded]

    @property
    def _those(self) -> list[ChapterInfo]:
        return says.those(self._chapters, self._chosen)

    # ---- what is chosen ----

    @Property(bool, constant=True)
    def onlyReads(self) -> bool:  # noqa: N802
        """Whether this is about the first reading alone."""
        return self._make is None

    @Property(QObject, constant=True)
    def rows(self) -> QObject:
        """Every chapter of the audiobook: ``chapter``, ``name``, ``note``, ``on``."""
        return self._rows

    @Property(str, notify=changed)
    def typed(self) -> str:
        """The choice as it is written."""
        return self._typed

    @Property(str, notify=changed)
    def error(self) -> str:
        """What is wrong with what was written."""
        return self._error

    @Property(str, notify=changed)
    def summary(self) -> str:
        """What will happen to them."""
        told = says.summary(self._those, reading=self.onlyReads, again=self.again)
        fetched = fetched_in_short(self.book.coming_again.value) if self.again else ""
        return f"{told} {fetched}".strip()

    @Property(str, notify=changed)
    def button(self) -> str:
        """What the main button says."""
        return says.button(self._those, reading=self.onlyReads, again=self.again)

    @Property(bool, notify=changed)
    def any(self) -> bool:
        """Whether there is anything to do."""
        return bool(self._chosen)

    @Property(bool, notify=changed)
    def againPossible(self) -> bool:  # noqa: N802
        """Whether something among them is finished, and nothing has to be read first."""
        those = self._those
        finished = any(map(says.is_finished, those))
        return not self.onlyReads and finished and all(c.has_script for c in those)

    @Property(bool, notify=changed)
    def again(self) -> bool:
        """Whether what is finished is recorded afresh as well."""
        return self._again and self.againPossible

    @Property(bool, notify=changed)
    def unread(self) -> bool:
        """Whether some of them could be read without recording them yet."""
        return not self.onlyReads and any(not c.has_script for c in self._those)

    # ---- choosing ----

    @Slot()
    def open(self) -> None:
        """Begin anew, with the next chapter that is due."""
        self._again = False
        self._choose(says.first_choice(self._chapters, reading=self.onlyReads))

    @Slot(int, bool)
    def tick(self, chapter: int, on: bool) -> None:
        """Take one in, or leave it out."""
        self._choose(self._chosen | {chapter} if on else self._chosen - {chapter})

    @Slot(bool)
    def tickAll(self, on: bool) -> None:  # noqa: N802
        """Take all of them, or none."""
        self._choose({c.index for c in self._chapters} if on else set())

    def _choose(self, chosen: set[int]) -> None:
        self._chosen = chosen
        self._typed, self._error = in_ranges(chosen), ""
        self._update()

    @Slot(str)
    def type(self, text: str) -> None:
        """Follow what somebody is writing, as far as it makes sense already."""
        self._typed, self._error = text, ""
        try:
            wanted = set(chapters_meant(text)) if text.strip() else set()
        except InvalidChangeError:
            wanted = self._chosen
        self._chosen = wanted & {c.index for c in self._chapters}
        self._update()

    @Slot(str)
    def settle(self, text: str) -> None:
        """Somebody is done writing: say what was wrong, or write it as we would."""
        try:
            wanted = set(chapters_meant(text)) if text.strip() else set()
        except InvalidChangeError as error:
            self._error = str(error)
            self._update()
            return
        self._choose(wanted & {c.index for c in self._chapters})
        if beyond := wanted - self._chosen:
            what = "chapter" if len(beyond) == 1 else "chapters"
            self._error = f"There is no {what} {in_ranges(beyond)} in this audiobook."
            self._update()

    @Slot(bool)
    def setAgain(self, again: bool) -> None:  # noqa: N802
        """Record afresh what is finished, or leave it as it is."""
        self._again = again
        if again:
            self.book.coming_again.want()
        self._update()

    # ---- doing it ----

    @Slot()
    def read(self) -> None:
        """Have them read, and nothing else."""
        self._read(sorted(self._chosen))

    @Slot()
    def go(self) -> None:
        """Do what the main button says."""
        if self._make:
            self._make(sorted(self._chosen), self.again)
        else:
            self.read()
