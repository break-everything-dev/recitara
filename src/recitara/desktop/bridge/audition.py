"""Hearing a voice: one of the character's own lines, or any words you like."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.editing.phases import voice_label
from recitara.contract.wording.cast import MANNERS
from recitara.desktop.bridge.loudspeaker import Loudspeaker, Track
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.model.typeset import typeset

if TYPE_CHECKING:
    from recitara.client import Client
    from recitara.desktop.bridge.character import CharacterBridge

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

PLAIN = "plain"
MAX_LENGTH = 600
"""The longest text that makes sense for trying a voice."""


def track_id(character: str, phase: int | None, words: str = "", manner: str = PLAIN) -> str:
    """Name what will be heard, so that two buttons for the same thing show the same."""
    return f"audition {character} {phase} {manner} {words}"


def audition_track(
    book: str,
    character: str,
    phase: int | None,
    words: str = "",
    manner: str = PLAIN,
    said: Callable[[str], None] | None = None,
) -> Track:
    """Let a character speak. ``said`` hears in a worker which words it was."""
    delivery = MANNERS[manner][1]

    def make(client: Client) -> bytes:
        audition = client.audition(book, character, text=words, phase=phase, delivery=delivery)
        if said:
            said(audition.text)
        return audition.wav

    return Track(track_id(character, phase, words, manner), make)


@QmlElement
@QmlUncreatable("The panel of a character has one.")
class AuditionBridge(QObject):
    """What the open character will say, how, and with which voice."""

    changed = Signal()
    _said = Signal(str, str)

    def __init__(self, person: CharacterBridge) -> None:
        super().__init__(person)
        self._person = person
        self._who = ""
        self._words = ""
        self._manner = PLAIN
        self._own_line = ""
        self._said.connect(self._remember)
        person.changed.connect(self._renew)

    def _renew(self) -> None:
        if self._person.id != self._who:
            # Somebody else has the stage: nothing is left of the lines before.
            self._who, self._words, self._own_line, self._manner = self._person.id, "", "", PLAIN
        self.changed.emit()

    @Slot(str, str)
    def _remember(self, who: str, words: str) -> None:
        if who == self._who:
            self._own_line = words
            self.changed.emit()

    # ---- what will be heard ----

    @Property(str, notify=changed)
    def words(self) -> str:
        """What the user wants to hear; empty for a line from the book."""
        return self._words

    @Slot(str)
    def setWords(self, words: str) -> None:  # noqa: N802
        """Let the character say something else."""
        if words != self._words:
            self._words = words
            self.changed.emit()

    @Property(str, notify=changed)
    def ownLine(self) -> str:  # noqa: N802
        """The line from the book that was heard last, or what an empty field means."""
        if not self._own_line:
            return "A line of their own from the book"
        return typeset(self._own_line)

    @Property(str, notify=changed)
    def problem(self) -> str:
        """What is wrong with the words."""
        long = len(self._words.strip()) > MAX_LENGTH
        return f"Only the first {MAX_LENGTH} letters are spoken." if long else ""

    @Property("QVariantList", constant=True)
    def manners(self) -> list[dict[str, str]]:
        """Ways to say it."""
        return [{"value": key, "text": words} for key, (words, _) in MANNERS.items()]

    @Property(str, notify=changed)
    def manner(self) -> str:
        """The one that was chosen."""
        return self._manner

    @Slot(str)
    def setManner(self, manner: str) -> None:  # noqa: N802
        """Say it in another way."""
        self._manner = manner
        self.changed.emit()

    @Property(str, notify=changed)
    def madeOf(self) -> str:  # noqa: N802
        """What the voice is made of, or nothing while there is none."""
        character = self._person.character
        if character is None:
            return ""
        label = voice_label(character, self._person.phase, self._person.engine)
        # A line may break between two voices, not between a number and its sign.
        return f"Voice made of {label}".replace(" %", "\u00a0%") if label else ""

    # ---- hearing it ----

    @Property(Loudspeaker, constant=True)
    def loudspeaker(self) -> QObject:
        """Where it is heard."""
        return self._person.hub.loudspeaker

    @Property(str, notify=changed)
    def track(self) -> str:
        """Id of what the button plays."""
        return track_id(self._person.id, self._person.phase, self._spoken, self._manner)

    @property
    def _spoken(self) -> str:
        return self._words.strip()[:MAX_LENGTH]

    def _make(self) -> Track:
        who, own = self._person.id, not self._spoken
        said: Any = (lambda words: self._said.emit(who, words)) if own else None
        return audition_track(
            self._person.book.id, who, self._person.phase, self._spoken, self._manner, said
        )

    @Slot()
    def toggle(self) -> None:
        """Let them speak, or be quiet again."""
        self._person.hub.loudspeaker.toggle(self._make())

    def play(self) -> None:
        """Let them speak from the beginning."""
        self._person.hub.loudspeaker.play(self._make())
