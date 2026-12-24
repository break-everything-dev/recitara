"""The panel of one character: what we know about them, how they sound, and changing it."""

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.errors import NotFoundError
from recitara.desktop.bridge.audition import AuditionBridge
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.timeline import TimelineBridge
from recitara.desktop.bridge.voice import VoiceBridge
from recitara.desktop.model.cast_words import PARTS, part_line, place_of
from recitara.desktop.model.character_changes import Change, in_cast, lock, rename, reuse
from recitara.desktop.model.format import capitalise
from recitara.desktop.model.phases import VoiceStretch, first_heard, voice_stretches
from recitara.desktop.model.typeset import typeset
from recitara.domain.cast import Cast, Character, CharacterRole
from recitara.domain.evidence import Evidence
from recitara.domain.voice import VoiceDesign

if TYPE_CHECKING:
    from recitara.client import Client, Versioned

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_FIRST = -1
"""The stretch to begin with, whichever that turns out to be."""


@QmlElement
@QmlUncreatable("The cast page has one.")
class CharacterBridge(Bridge):
    """Whoever is open on the cast page."""

    changed = Signal()

    def __init__(self, hub: Hub, book: OpenBook, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self.book = book
        self.id = ""
        self.position = _FIRST
        self.character: Character | None = None
        self.stretches: list[VoiceStretch] = []
        self._audition = AuditionBridge(self)
        self._voice = VoiceBridge(self)
        self._timeline = TimelineBridge(self)
        self._needs(book.project, book.chapters, book.cast)
        self._likes(hub.services.engines)

    # ---- who it is about ----

    def show(self, character: str, attribute: str = "") -> None:
        """Turn to somebody, and open one attribute of their voice."""
        if character != self.id:
            self.id, self.position = character, _FIRST
        self._voice.look_at(attribute)
        self._update()

    def turn_to(self, position: int) -> None:
        """Look at another stretch of the book."""
        self.position = position
        self._update()

    def _update(self) -> None:
        cast = self.book.cast.value
        self.character = cast.get(self.id) if cast else None
        chapters = self.book.chapters.value or []
        self.stretches = voice_stretches(self.character, chapters) if self.character else []
        if self.position == _FIRST and self.stretches:
            self.position = first_heard(self.stretches, chapters)
        self.position = min(self.position, len(self.stretches) - 1)
        super()._update()

    def quotes(self, evidence: Sequence[Evidence]) -> list[dict[str, Any]]:
        """Return quotations for ``Evidence.qml``, each with its place in the text."""
        chapters = self.book.chapters.value or []
        return [
            {
                "text": typeset(e.quote),
                "place": place_of(e, chapters),
                "chapter": e.span.chapter,
                "start": e.span.start,
            }
            for e in evidence
        ]

    @property
    def phase(self) -> int | None:
        """Position of the open stretch in ``character.phases``; ``None``: the usual voice."""
        return self.stretches[self.position].phase if self.stretches else None

    @property
    def engine(self) -> str:
        """The speech engine whose voices this book uses."""
        project = self.book.project.value
        return project.engine if project else ""

    @property
    def design(self) -> VoiceDesign:
        """The voice in the open stretch, as it is described."""
        return self.stretches[self.position].design if self.stretches else VoiceDesign()

    # ---- what the panel shows ----

    @Property(AuditionBridge, constant=True)
    def audition(self) -> AuditionBridge:
        """Hearing the voice."""
        return self._audition

    @Property(VoiceBridge, constant=True)
    def voice(self) -> QObject:
        """How it sounds, and why."""
        return self._voice

    @Property(TimelineBridge, constant=True)
    def timeline(self) -> QObject:
        """Changing it during the book."""
        return self._timeline

    @Property(str, notify=changed)
    def name(self) -> str:
        """The name of the open character."""
        return self.character.name if self.character else ""

    @Property(str, notify=changed)
    def part(self) -> str:
        """How large their part is, and what else they are called."""
        return part_line(self.character) if self.character else ""

    @Property(str, notify=changed)
    def summary(self) -> str:
        """Who they are."""
        return self.character.summary if self.character else ""

    @Property(bool, notify=changed)
    def narrator(self) -> bool:
        """Whether this is who tells the story."""
        return self.character is not None and self.character.role is CharacterRole.NARRATOR

    @Property(str, notify=changed)
    def role(self) -> str:
        """The size of their part."""
        return self.character.role.value if self.character else ""

    @Property("QVariantList", constant=True)
    def roles(self) -> list[dict[str, str]]:
        """What it could be."""
        return [
            {"value": role.value, "text": capitalise(words)}
            for role, words in PARTS.items()
            if role is not CharacterRole.NARRATOR
        ]

    @Property(str, notify=changed)
    def aliases(self) -> str:
        """Their other names, one on each line."""
        return "\n".join(self.character.aliases) if self.character else ""

    @Property("QVariantList", notify=changed)
    def traits(self) -> list[dict[str, Any]]:
        """What else the reading found."""
        return [
            {
                "label": capitalise(trait.attribute),
                "words": capitalise(trait.detail.value),
                "basis": trait.detail.basis.value,
                "reason": trait.detail.reason,
                "quotes": self.quotes(trait.detail.evidence),
            }
            for trait in (self.character.traits if self.character else ())
        ]

    # ---- what the user decides about them ----

    @Property(bool, notify=changed)
    def locked(self) -> bool:
        """Whether nothing but the user changes this voice."""
        return self.character is not None and self.character.voice_locked

    @Slot(bool)
    def setLocked(self, locked: bool) -> None:  # noqa: N802
        """Lock the voice, or unlock it."""
        self.save(lock(locked))

    @Property(bool, notify=changed)
    def reused(self) -> bool:
        """Whether the voice comes along to the next book of the series."""
        return self.character is not None and self.character.reuse_voice

    @Slot(bool)
    def setReused(self, wanted: bool) -> None:  # noqa: N802
        """Take it along, or leave it here."""
        self.save(reuse(wanted))

    @Slot(str, str, str)
    def rename(self, name: str, aliases: str, role: str) -> None:
        """Correct the names and the size of the part."""
        self.save(rename(name, aliases, CharacterRole(role)))

    # ---- sending changes ----

    def save(
        self,
        change: Change,
        *,
        settled: Callable[[], None] | None = None,
        refused: Callable[[], None] | None = None,
    ) -> None:
        """Change the open character: here at once, and in the service in the background."""
        document, book, who = self.book.cast, self.book.id, self.id

        def send(client: "Client", version: str | None) -> "Versioned[Character]":
            latest = document.known.get(who) if document.known else None
            if latest is None:
                raise NotFoundError("This character is not in the cast any more.")
            return client.replace_character(book, change(latest), based_on=version)

        self.send(send, lambda cast: in_cast(cast, who, change), settled, refused)

    def send(
        self,
        send: "Callable[[Client, str | None], Versioned[Character]]",
        expect: Callable[[Cast], Cast] = lambda cast: cast,
        settled: Callable[[], None] | None = None,
        refused: Callable[[], None] | None = None,
    ) -> None:
        """Send a change that answers with the character as it is then."""
        who = self.id

        def taken_back(words: str) -> None:
            self.hub.notices.problem(words)
            if refused:
                refused()

        self.book.cast.change(
            send,
            expect=expect,
            settle=_with,
            settled=lambda _: settled() if settled else None,
            refused=taken_back,
            part=lambda cast: cast.get(who),
        )


def _with(cast: Cast, character: Character) -> Cast:
    """Put in what the service made of a character, unless they are gone by now."""
    return in_cast(cast, character.id, lambda _: character)
