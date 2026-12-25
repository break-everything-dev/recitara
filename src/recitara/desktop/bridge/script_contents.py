"""The chapters that have a script, and what there is to check in them: the bar above the page."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.wording.format import chapter_name
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.model.attribution import lines_to_check
from recitara.desktop.model.next_step import Section
from recitara.desktop.model.script_notes import checks_words

if TYPE_CHECKING:
    from recitara.desktop.bridge.script import ScriptBridge

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
@QmlUncreatable("The bridge of the script has it.")
class ScriptContents(QObject):
    """Which chapters there are, which is open, and where something waits."""

    changed = Signal()

    def __init__(self, page: ScriptBridge) -> None:
        super().__init__(page)
        self._page = page
        page.changed.connect(self.changed)

    @Property("QVariantList", notify=changed)
    def chapters(self) -> list[dict[str, str]]:
        """Every chapter with a script, and how much there is to check."""
        return [
            {
                "value": str(c.index),
                "text": chapter_name(c.title, c.index)
                + (f", {c.lines_to_check} to check" if c.lines_to_check else ""),
            }
            for c in self._page.readable()
        ]

    @Property(str, notify=changed)
    def chapter(self) -> str:
        """The open chapter."""
        return str(self._page.index)

    def _neighbour(self, step: int) -> str:
        indexes = [c.index for c in self._page.readable()]
        if self._page.index not in indexes:
            return ""
        at = indexes.index(self._page.index) + step
        return str(indexes[at]) if 0 <= at < len(indexes) else ""

    @Property(str, notify=changed)
    def previousChapter(self) -> str:  # noqa: N802
        """The one before, if there is one."""
        return self._neighbour(-1)

    @Property(str, notify=changed)
    def nextChapter(self) -> str:  # noqa: N802
        """The one after, if there is one."""
        return self._neighbour(1)

    @Slot(str)
    def openChapter(self, chapter: str) -> None:  # noqa: N802
        """Turn to another chapter."""
        if chapter:
            self._page.hub.navigation.openPart(Section.SCRIPT, chapter)

    # ---- lines to check ----

    @Property(int, notify=changed)
    def toCheck(self) -> int:  # noqa: N802
        """How many lines of this chapter the reading was not sure about."""
        return len(lines_to_check(self._page.view.script.segments)) if self._page.view.script else 0

    @Property(str, notify=changed)
    def checks(self) -> str:
        """The same in words."""
        return checks_words(self.toCheck) if self._page.view.script else ""

    @Property("QVariantMap", notify=changed)
    def checkNext(self) -> dict[str, str]:  # noqa: N802
        """Another chapter with lines to check, as ``chapter`` and what to call it."""
        others = [
            c for c in self._page.readable() if c.index != self._page.index and c.lines_to_check
        ]
        after = next(
            (c for c in others if c.index > self._page.index), others[0] if others else None
        )
        if after is None:
            return {}
        return {
            "chapter": str(after.index),
            "text": f"Go to {chapter_name(after.title, after.index)}",
        }
