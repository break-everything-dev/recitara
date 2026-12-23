"""Names and unusual words of a book: how they are said, to be heard and changed."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.words import WordInfo
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.loudspeaker import Loudspeaker, Track
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model.unusual_words import (
    AT_FIRST,
    details,
    expected,
    in_order,
    is_listed,
    matching,
    row,
    summary,
)

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_ROW = ("word", "said", "basis", "known", "doubtful", "often")


@QmlElement
@QmlUncreatable("The bridge of the script has it.")
class UnusualWordsBridge(Bridge):
    """The words that a voice might stumble over, those that need an ear first."""

    changed = Signal()
    kept = Signal()
    """A decision has arrived."""

    def __init__(self, hub: Hub, book: OpenBook, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self._book = book
        self._rows = Rows(_ROW, "word", self)
        self._search = ""
        self._most = AT_FIRST
        self._opened = ""
        self._order: list[str] = []

    @Slot()
    def open(self) -> None:
        """Fetch the list. Nobody needs it before, and for an older book it is made now."""
        self._search, self._most, self._opened, self._order = "", AT_FIRST, "", []
        self._needs(self._book.words)
        self._update()

    def _update(self) -> None:
        self._order = in_order(self._book.words.value or [], self._order)
        self._rows.show([row(word) for word in self._found()[: self._most]])
        super()._update()

    def _words(self) -> list[WordInfo]:
        # A word that was decided comes last next time. Now it stays where the user is looking.
        places = {word: place for place, word in enumerate(self._order)}
        return sorted(self._book.words.value or [], key=lambda word: places[word.written])

    def _found(self) -> list[WordInfo]:
        return matching(self._words(), self._search)

    # ---- the list ----

    @Property(QObject, constant=True)
    def rows(self) -> QObject:
        """The words on show."""
        return self._rows

    @Property(str, notify=changed)
    def summary(self) -> str:
        """How many there are, and how many are doubtful."""
        return summary(self._words())

    @Property(int, notify=changed)
    def hidden(self) -> int:
        """How many more there are."""
        return max(0, len(self._found()) - self._most)

    @Slot()
    def showMore(self) -> None:  # noqa: N802
        """Show the next ones."""
        self._most += 2 * AT_FIRST
        self._update()

    @Slot(str)
    def search(self, words: str) -> None:
        """Show only words that are written or said like this."""
        self._search, self._most = words.strip(), AT_FIRST
        self._update()

    @Property(str, notify=changed)
    def missing(self) -> str:
        """What was searched for, if it is not on the list: it can be put there."""
        return "" if is_listed(self._words(), self._search) else self._search

    # ---- one word ----

    @Property(str, notify=changed)
    def opened(self) -> str:
        """The word whose entry is open."""
        return self._opened

    @Slot(str)
    def toggle(self, word: str) -> None:
        """Open an entry, or close it again."""
        self._opened = "" if word == self._opened else word
        self._update()

    @Property("QVariantMap", notify=changed)
    def details(self) -> dict[str, Any]:
        """What there is to know about the open one."""
        found = next((word for word in self._words() if word.written == self._opened), None)
        return dict(details(found)) if found else {}

    @Property(Loudspeaker, constant=True)
    def loudspeaker(self) -> QObject:
        """Where it is heard."""
        return self.hub.loudspeaker

    @Slot(str, str, bool, result=str)
    def track(self, word: str, said: str, in_sentence: bool) -> str:
        """Return the id of a sound, to know which button is the one that plays."""
        return f"word {word} {in_sentence} {said.strip()}"

    @Slot(str, str, bool)
    def hear(self, word: str, said: str, in_sentence: bool) -> None:
        """Let the narrator say it; if ``said`` is not empty, like that."""
        book = self._book.id
        self.hub.loudspeaker.toggle(
            Track(
                id=self.track(word, said, in_sentence),
                make=lambda client: (
                    client.hear_word(book, word, said=said, in_sentence=in_sentence).wav
                ),
            )
        )

    @Slot(str, str)
    def say(self, word: str, said: str) -> None:
        """Have a word said like this from now on. An empty text forgets it."""
        word, said = word.strip(), said.strip()
        self._set_busy(word)

        def settled(_: list[WordInfo]) -> None:
            self._set_busy("")
            self.kept.emit()

        def refused(problem: str) -> None:
            self._set_busy("")
            self.hub.notices.problem(problem)

        self._book.words.change(
            lambda client, _: client.change_word(self._book.id, word, said),
            expect=lambda words: expected(words, word, said),
            settle=lambda _, answer: answer,
            settled=settled,
            refused=refused,
        )
