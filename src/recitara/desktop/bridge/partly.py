"""Less than the whole book, to hear how it will sound; or the whole book once more."""

from collections.abc import Callable

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.chapter_choice import ChapterChoice
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.model.chapter_choice import before_starting_over, can_start_over, trial
from recitara.desktop.model.making import Plan, chosen_engine, fetched_in_short, plan_of

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


Go = Callable[[str, list[int] | None, bool], None]
"""Starts the way to finished files: what the page calls busy meanwhile, which chapters, and
whether to record afresh what is up to date."""


@QmlElement
@QmlUncreatable("The page where the recording is made has one.")
class PartlyBridge(Bridge):
    """Three ways beside the big button: the first chapter, some of them, or all of it again."""

    changed = Signal()

    def __init__(
        self,
        hub: Hub,
        book: OpenBook,
        go: Go,
        read: Callable[[list[int]], None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(hub, parent)
        self.book = book
        self._go = go
        self._some = ChapterChoice(
            hub, book, read, lambda chapters, again: go("some", chapters, again), self
        )
        self._needs(book.project, book.chapters)
        self._likes(hub.services.engines)
        book.coming_again.changed.connect(self._update)

    def _update(self) -> None:
        if self._plan and can_start_over(self._plan):
            self.book.coming_again.want()
        super()._update()

    @property
    def _plan(self) -> Plan | None:
        project, chapters = self.book.project.value, self.book.chapters.value
        return plan_of(project, chapters) if project and chapters is not None else None

    @Property(ChapterChoice, constant=True)
    def some(self) -> QObject:
        """Some chapters instead of all."""
        return self._some

    @Property(bool, notify=changed)
    def several(self) -> bool:
        """Whether there is more than one chapter to choose from."""
        return self._plan is not None and len(self._plan.included) > 1

    # ---- one chapter first ----

    @Property(bool, notify=changed)
    def trialPossible(self) -> bool:  # noqa: N802
        """Whether nothing is recorded yet, so that trying one chapter makes sense."""
        return self._plan is not None and trial(self._plan) is not None

    @Slot()
    def tryFirst(self) -> None:  # noqa: N802
        """Make the first chapter alone, to hear how the book will sound."""
        first = trial(self._plan) if self._plan else None
        if first is not None:
            self._go("first", [first], False)

    # ---- everything once more ----

    @Property(str, notify=changed)
    def beforeStartingOver(self) -> str:  # noqa: N802
        """What recording the whole book again costs; empty while there is nothing to repeat."""
        plan, project = self._plan, self.book.project.value
        if plan is None or project is None or not can_start_over(plan):
            return ""
        settings, engines = project.settings, self.hub.services.engines.value or []
        engine = chosen_engine(settings, engines, settings.language)
        costs = before_starting_over(plan, engine.info if engine else None)
        return f"{costs} {fetched_in_short(self.book.coming_again.value)}".strip()

    @Slot()
    def startOver(self) -> None:  # noqa: N802
        """Record the whole book again. The page has asked before."""
        self._go("over", None, True)
