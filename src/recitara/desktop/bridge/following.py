"""The page that is being read aloud: which words are heard, and playing from any of them."""

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.editing.lines import TextRange
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.document import Document
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.prose import ProseText
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.model.delivery import describe_delivery
from recitara.desktop.model.following import Passage, heard_at, moment_of, passages
from recitara.desktop.model.voice_colour import assign_colours
from recitara.domain.script import Segment

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
@QmlUncreatable("The player has one.")
class FollowingBridge(Bridge):
    """The text of the chapter in the player.

    ``play`` starts the chapter at a moment. The player calls ``hear`` whenever time has gone on.
    """

    changed = Signal()
    moved_on = Signal(int)
    """Other words are heard: the place in the text to keep in view."""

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
        self._open: tuple[Document[Any], ...] = ()
        self._shown: tuple[object, ...] = ()
        self._passages: list[Passage] = []
        self._heard: TextRange | None = None
        self._time: float | None = None
        self._text = ProseText(hub.appearance, self)
        self._likes(book.cast)

    def turn_to(self, index: int | None) -> None:
        """Show another chapter."""
        if index == self._index:
            return
        self._index = index
        self._drop(*self._open)
        self._open, self._time = (), None
        if index is None:
            return
        book = self.book
        needed, liked = (
            (book.chapter(index), book.script(index)),
            (book.timeline(index), book.report(index)),
        )
        self._open = (*needed, *liked)
        self._needs(*needed)
        self._likes(*liked)

    def _update(self) -> None:
        self._show()
        super()._update()

    def _show(self) -> None:
        """Set the text in type, if any of what it is made of has changed."""
        if self._index is None or not self.ready:
            return
        book, index = self.book, self._index
        chapter, script = book.chapter(index).value, book.script(index).value
        timeline, report, cast = (
            book.timeline(index).value,
            book.report(index).value,
            book.cast.value,
        )
        made_of = (chapter, script, timeline, report, cast)
        if chapter is None or script is None or made_of == self._shown:
            return
        self._shown = made_of
        characters = cast.characters if cast else ()
        names = {c.id: c.name for c in characters}

        def describe(segment: Segment) -> str:
            how = describe_delivery(segment.delivery)
            name = names.get(segment.speaker, "Narrator")
            return f"{name}, {how}. Play from here" if how else f"{name}. Play from here"

        self._text.show(chapter, script, assign_colours(characters), describe)
        clips = report.clips if report else ()
        self._passages = passages(timeline or [], script.segments, chapter.text, clips)
        self._heard = None
        self.hear(self._time)

    @Property(ProseText, constant=True)
    def text(self) -> QObject:
        """The chapter, for ``Prose``."""
        return self._text

    @Property(bool, notify=changed)
    def playable(self) -> bool:
        """Whether we know when each line is heard. Without that it is a page to read."""
        return bool(self._passages)

    def hear(self, time: float | None) -> None:
        """Light up what is heard at a moment, or nothing."""
        self._time = time
        if self._index is None:
            return
        chapter = self.book.chapter(self._index).value
        heard = (
            heard_at(self._passages, chapter.text, time)
            if chapter is not None and time is not None
            else None
        )
        if heard != self._heard:
            self._heard = heard
            self._text.hear(heard)
            if heard:
                self.moved_on.emit(heard.start)

    @Property(int, notify=changed)
    def place(self) -> int:
        """The place in the text that is heard, or -1. For a page that has just been opened."""
        return self._heard.start if self._heard else -1

    @Slot(int)
    def playFrom(self, offset: int) -> None:  # noqa: N802
        """Play the sentence at a place in the text, and go on from there."""
        chapter = self.book.chapter(self._index).value if self._index is not None else None
        moment = moment_of(self._passages, chapter.text, offset) if chapter else None
        if moment is not None:
            self._play(moment)
