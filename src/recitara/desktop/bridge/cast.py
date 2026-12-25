"""The page about who speaks, and how they sound."""

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.editing.phases import VoiceStretch, first_heard, voice_stretches
from recitara.contract.errors import NotReadyError
from recitara.contract.requests import NewCharacterRequest
from recitara.contract.wording.format import capitalise, count, join
from recitara.contract.wording.voices import describe_voice
from recitara.desktop.bridge.audition import audition_track, track_id
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.cast_transfer import CastTransferBridge
from recitara.desktop.bridge.character import CharacterBridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.navigation import Place
from recitara.desktop.bridge.newcomer import NewcomerBridge
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.model.cast_list import (
    FILTERS,
    ROLE_HEADINGS,
    CastFilter,
    filter_cast,
    group_by_role,
)
from recitara.desktop.model.next_step import Section
from recitara.desktop.model.voice_colour import VoiceColours, assign_colours
from recitara.domain.cast import NARRATOR_ID, Cast, Character, CharacterRole

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_FIELDS = (
    "character", "heading", "name", "aliases", "phrases", "more", "lines", "share",
    "hue", "locked", "role", "track",
)  # fmt: skip


@QmlElement
@QmlUncreatable("The frame of the book makes it.")
class CastBridge(Bridge):
    """The list of everybody, and the panel of the one who is open."""

    changed = Signal()

    def __init__(self, hub: Hub, book: OpenBook, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self.book = book
        self._query = ""
        self._filter = CastFilter.ALL
        self._colours: VoiceColours = {}
        self._people = Rows(_FIELDS, key="character", parent=self)
        self._person = CharacterBridge(hub, book, self)
        self._transfer = CastTransferBridge(hub, book, self)
        self._newcomer = NewcomerBridge(self._join, self)
        self._shown: Place | None = None
        self._listed: tuple[object, ...] = ()
        hub.navigation.changed.connect(self._update)
        self._needs(book.project, book.chapters, book.cast)

    @property
    def _cast(self) -> Cast:
        return self.book.cast.value or Cast()

    def _update(self) -> None:
        self._list()
        place = self.hub.navigation.place
        if self.book.cast.value and place.section in {"", Section.CAST}:
            # A phrase asks about an attribute once; closing it again must be possible.
            asked = place.detail if place != self._shown else ""
            self._shown = place
            self._person.show(self.open, asked)
        super()._update()

    def _list(self) -> None:
        """Work out the list, unless only somebody else was opened: that has to be instant."""
        source = (self.book.cast.value, self.book.chapters.value, self._query, self._filter)
        if source == self._listed:
            return
        self._listed = source
        self._colours = assign_colours(self._cast.characters)
        shown = filter_cast(self._cast.characters, self._query, self._filter)
        most = max((c.line_count for c in self._cast.characters if _speaks(c)), default=1)
        self._people.show(
            [
                self._row(character, "" if n else ROLE_HEADINGS[role], max(1, most))
                for role, members in group_by_role(shown)
                for n, character in enumerate(members)
            ]
        )

    def _row(self, character: Character, heading: str, most: int) -> dict[str, Any]:
        stretch = self._first(character)
        colour = self._colours.get(character.id)
        phrases = [
            {"attribute": p.attribute, "text": p.text, "basis": p.basis.value}
            for p in describe_voice(stretch.design)
        ]
        phrases[0]["text"] = capitalise(phrases[0]["text"])
        return {
            "character": character.id,
            "heading": heading if _speaks(character) else "",
            "name": character.name,
            "aliases": f"also {join(character.aliases)}" if character.aliases else "",
            "phrases": phrases,
            "more": "Changes in the course of the book." if len(character.phases) > 1 else "",
            "lines": count(character.line_count, "line") if _speaks(character) else "",
            "share": character.line_count / most,
            "hue": colour.hue if colour else -1,
            "locked": character.voice_locked,
            "role": character.role.value,
            "track": track_id(character.id, stretch.phase),
        }

    def _first(self, character: Character) -> VoiceStretch:
        """Return the voice that stands for a character in the list."""
        chapters = self.book.chapters.value or []
        stretches = voice_stretches(character, chapters)
        return stretches[first_heard(stretches, chapters)]

    # ---- the list ----

    @Property(bool, notify=changed)
    def nobody(self) -> bool:
        """Whether there is no cast yet, because nobody has read the book."""
        return self.book.cast.value is None and isinstance(self.book.cast.problem, NotReadyError)

    @Property(QObject, constant=True)
    def people(self) -> QObject:
        """Everybody the search and the filter let through."""
        return self._people

    @Property(str, notify=changed)
    def count(self) -> str:
        """How many there are altogether."""
        return count(len(self._cast.characters), "voice")

    @Property(str, notify=changed)
    def query(self) -> str:
        """The name that is being looked for."""
        return self._query

    @Slot(str)
    def search(self, query: str) -> None:
        """Show only those who have these words in their names."""
        self._query = query
        self._update()

    @Property("QVariantList", constant=True)
    def filters(self) -> list[dict[str, str]]:
        """Parts of the cast that can be shown alone."""
        return [{"value": which.value, "text": words} for which, words in FILTERS.items()]

    @Property(str, notify=changed)
    def filter(self) -> str:
        """The one that is shown."""
        return self._filter.value

    @Slot(str)
    def setFilter(self, which: str) -> None:  # noqa: N802
        """Show another part of the cast."""
        self._filter = CastFilter(which)
        self._update()

    # ---- who is open ----

    @Property(bool, notify=changed)
    def chosen(self) -> bool:
        """Whether the user has opened somebody. Without that, the first one is shown."""
        return self._cast.get(self.hub.navigation.place.part) is not None

    @Property(str, notify=changed)
    def open(self) -> str:
        """Id of whoever the panel is about."""
        part = self.hub.navigation.place.part
        if self._cast.get(part):
            return part
        first = self._people.rows or [{"character": c.id} for c in self._cast.characters]
        return str(first[0]["character"]) if first else ""

    @Property(int, notify=changed)
    def openRow(self) -> int:  # noqa: N802
        """Where they stand in the list; negative if the search has left them out."""
        who = self.open
        rows = self._people.rows
        return next((n for n, row in enumerate(rows) if row["character"] == who), -1)

    @Property(CharacterBridge, constant=True)
    def person(self) -> Bridge:
        """Their panel."""
        return self._person

    @Property(int, notify=changed)
    def hue(self) -> int:
        """The pen of whoever is open; negative for the narrator."""
        colour = self._colours.get(self.open)
        return colour.hue if colour else -1

    @Slot(str)
    @Slot(str, str)
    def show(self, character: str, attribute: str = "") -> None:
        """Open somebody, and perhaps one attribute of their voice."""
        place = Place("book", self.book.id, Section.CAST, character, attribute)
        # Going back should leave the cast, and not show everybody again one by one.
        self.hub.navigation.go(place, instead=self.chosen)

    @Slot()
    def showAll(self) -> None:  # noqa: N802
        """Close the panel, where it takes the room of the list."""
        self.hub.navigation.go(Place("book", self.book.id, Section.CAST), instead=True)

    @Slot(str)
    def hear(self, character: str) -> None:
        """Let somebody say a line, or be quiet again."""
        found = self._cast.get(character)
        if found:
            track = audition_track(self.book.id, character, self._first(found).phase)
            self.hub.loudspeaker.toggle(track)

    @Slot(str, bool)
    def lock(self, character: str, locked: bool) -> None:
        """Lock a voice from the menu of the list, or unlock it."""
        self.show(character)
        self._person.setLocked(locked)

    # ---- the cast as a whole ----

    @Property(CastTransferBridge, constant=True)
    def transfer(self) -> Bridge:
        """Taking voices from another book, and handing them on."""
        return self._transfer

    @Property(NewcomerBridge, constant=True)
    def newcomer(self) -> NewcomerBridge:
        """Somebody whom the reading missed."""
        return self._newcomer

    def _join(
        self,
        request: NewCharacterRequest,
        _: str,
        joined: Callable[[Character], None],
        refused: Callable[[str], None],
    ) -> None:
        def settled(character: Character) -> None:
            if self.hub.navigation.place.section == Section.CAST:
                self.show(character.id)
            joined(character)

        self.book.cast.change(
            # The version it names is that of the character, and not of the cast.
            lambda client, _: client.add_character(self.book.id, request).value,
            settle=Cast.replace,
            refused=refused,
            settled=settled,
        )

    @Property("QVariantList", notify=changed)
    def others(self) -> list[dict[str, str]]:
        """Who the open character could be the same person as."""
        who = self.open
        people = [c for c in self._cast.characters if c.id != who and _speaks(c)]
        known = [{"value": c.id, "text": c.name} for c in sorted(people, key=lambda c: c.name)]
        return [{"value": "", "text": "Nobody else"}, *known]

    @Slot(str)
    def merge(self, keep: str) -> None:
        """Give all lines of the open character to somebody else, who is the same person."""
        absorbed, kept = self._cast.get(self.open), self._cast.get(keep)
        if absorbed is None or kept is None:
            return

        def done(cast: Cast) -> None:
            self.book.cast.put(cast)
            self.show(keep)
            self.book.refresh()

        self._do(
            "merge",
            lambda client: client.merge_characters(self.book.id, keep=keep, absorb=absorbed.id),
            done,
            said=f"{absorbed.name} and {kept.name} are now one person.",
        )

    @Property(str, notify=changed)
    def teller(self) -> str:
        """Id of the character who tells the story, or nothing for a narrator."""
        return self._cast.narrator_is or ""

    @Property("QVariantList", notify=changed)
    def tellers(self) -> list[dict[str, str]]:
        """Who could tell it."""
        people = sorted((c for c in self._cast.characters if _speaks(c)), key=lambda c: c.name)
        known = [{"value": c.id, "text": c.name} for c in people]
        return [{"value": "", "text": "A voice of its own"}, *known]

    @Slot(str)
    def setTeller(self, character: str) -> None:  # noqa: N802
        """Let a character tell the story, for books that say "I"."""
        document = self.book.cast

        def told(cast: Cast) -> Cast:
            return cast.model_copy(update={"narrator_is": character or None})

        document.change(
            lambda client, version: client.replace_cast(
                self.book.id, told(document.known or Cast()), based_on=version
            ),
            expect=told,
            settle=lambda _, answer: answer,
            refused=self.hub.notices.problem,
        )


def _speaks(character: Character) -> bool:
    """Whether somebody has lines of their own, as everybody but the narrator does."""
    return character.role is not CharacterRole.NARRATOR and character.id != NARRATOR_ID
