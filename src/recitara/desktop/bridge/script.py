"""The page about who says what, and what is heard around it."""

from typing import Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.editing.lines import needs_check
from recitara.contract.projects import ChapterInfo
from recitara.contract.requests import SegmentPatch
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.navigation import Place, offset_of
from recitara.desktop.bridge.newcomer import NewcomerBridge
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.prose import ProseText
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.script_contents import ScriptContents
from recitara.desktop.bridge.script_edits import ScriptEdits
from recitara.desktop.bridge.script_margins import ScriptMargins
from recitara.desktop.bridge.script_note import ScriptNote
from recitara.desktop.bridge.script_sounds import ScriptSounds
from recitara.desktop.bridge.script_view import ScriptInView
from recitara.desktop.bridge.tracks import line_track
from recitara.desktop.bridge.unusual_words import UnusualWordsBridge
from recitara.desktop.model.attribution import neighbour_to_check
from recitara.desktop.model.next_step import Section
from recitara.desktop.model.script_notes import (
    NoteKind,
    OpenNote,
    about_line,
    name_of,
)
from recitara.desktop.model.sounds import whole_words
from recitara.desktop.model.voice_colour import assign_colours
from recitara.domain.script import Segment

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_THE_TOP = -1000.0
"""Above everything on the page."""


@QmlElement
@QmlUncreatable("The frame of the book makes it.")
class ScriptBridge(Bridge):
    """One chapter of the script, with a line that is the current one and perhaps a note open."""

    changed = Signal()
    arrived = Signal()
    """Another chapter shows, or a line far away was asked for: see ``arrival``."""
    reveal = Signal(float, float)
    """Bring a part of the page into view, from top to bottom."""
    speakerWanted = Signal()  # noqa: N815
    """The keyboard goes to the field for who speaks."""

    def __init__(self, hub: Hub, book: OpenBook, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self.book = book
        self.index = -1
        self._current = ""
        self._scrolled: dict[int, float] = {}
        self._followed: Place | None = None
        self._detail, self._settled = "", False
        self._parts: tuple[Any, ...] = ()
        self.edits = ScriptEdits(book, hub.notices, lambda: self.index)
        self._text = ProseText(hub.appearance, self)
        self.view = ScriptInView(book, self._text)
        self._margins = ScriptMargins(self._text, hub.appearance, self)
        self._contents = ScriptContents(self)
        self._note = ScriptNote(self)
        self._sounds = ScriptSounds(self, self._note)
        self._said = UnusualWordsBridge(hub, book, self)
        self._newcomer = NewcomerBridge(self.edits.give_to_newcomer, self)
        self._newcomer.joined.connect(self._welcome)
        self._note.changed.connect(self.changed)
        hub.navigation.changed.connect(self._turn)
        self._needs(book.project, book.chapters)

    # ---- which chapter ----

    def _update(self) -> None:
        if self.book.project.value and self.book.chapters.value and not self.blank:
            if self.book.cast not in self._optional:
                self._likes(self.book.cast)
            self._turn()
        super()._update()

    def _turn(self) -> None:
        """Follow the address: a chapter, and perhaps something in it."""
        place, book = self.hub.navigation.place, self.book.id
        here = (place.book, place.section) == (book, Section.SCRIPT)
        if not here:
            self._followed = None
        if self.blank or not self.book.chapters.value or not (here or self.index < 0):
            return
        if here and place.part.isdecimal():
            index = int(place.part)
        else:
            index = self.index if self.index >= 0 else self._first()
        if index != self.index:
            self._open_chapter(index)
        if here and place != self._followed:
            # Once, and not again with every piece of news about the book.
            self._followed, self._detail = place, place.detail
        self._show()

    def _first(self) -> int:
        """Return the first chapter that has a script."""
        readable = self.readable()
        return readable[0].index if readable else 0

    def _open_chapter(self, index: int) -> None:
        if self.index >= 0:
            self._drop(self.book.chapter(self.index), self.book.script(self.index))
        self.index, self._parts, self._current = index, (), ""
        self._settled = False
        self.view.clear()
        self._note.show(None)
        self._text.mark("")
        # They are liked and not needed: the chapter before stays until this one is there.
        self._likes(self.book.chapter(index), self.book.script(index))

    def _show(self) -> None:
        """Put the chapter on the page, as soon as its parts are there."""
        parts = (
            self.book.chapter(self.index).value,
            self.book.script(self.index).value,
            self.book.cast.value,
        )
        chapter, script, cast = parts
        if chapter is None or script is None or cast is None:
            return
        fresh = not self._parts
        if not self._parts or any(a is not b for a, b in zip(self._parts, parts, strict=True)):
            self._parts = parts
            self.view.show(chapter, script, cast)
            colours = assign_colours(cast.characters)
            self._margins.show(script, colours, lambda speaker: name_of(cast, speaker))
            self._text.show(
                chapter, script, colours, lambda s: about_line(s, name_of(cast, s.speaker))
            )
            self._note.refresh()
        if self._detail:
            line = self._line_named(self._detail)
            self._detail = ""
            if line:
                self._go(line, note=True, arrive=True)
                return
        if fresh:
            self.arrived.emit()

    def _line_named(self, detail: str) -> str:
        offset = offset_of(detail)
        if offset is not None:
            return self._text.lineOf(offset)
        return detail if self.view.segment(detail) else ""

    def readable(self) -> list[ChapterInfo]:
        """Return the chapters that have a script and are part of the reading."""
        return [c for c in self.book.chapters.value or [] if c.has_script and not c.excluded]

    @Property(bool, notify=changed)
    def blank(self) -> bool:
        """Whether the book has not been read yet, so that there is no script."""
        project = self.book.project.value
        done = project is not None and project.stages.analysed.done
        return not done or not self.readable()

    @Property(bool, notify=changed)
    def set(self) -> bool:
        """Whether the chapter is on the page."""
        return bool(self._parts)

    @Property(str, notify=changed)
    def missing(self) -> str:
        """Why the chapter is not on the page, if something went wrong."""
        if self._parts or self.index < 0:
            return ""
        wanted = (self.book.chapter(self.index), self.book.script(self.index), self.book.cast)
        return next((str(d.problem) for d in wanted if d.value is None and d.problem), "")

    # ---- what the page shows ----

    @Property(ScriptContents, constant=True)
    def contents(self) -> ScriptContents:
        """The chapters, for the bar above the page."""
        return self._contents

    @Property(ProseText, constant=True)
    def text(self) -> ProseText:
        """The chapter, set in type."""
        return self._text

    @Property(ScriptMargins, constant=True)
    def margins(self) -> ScriptMargins:
        """What stands beside it."""
        return self._margins

    @Property(ScriptNote, constant=True)
    def note(self) -> ScriptNote:
        """The note that is open for writing."""
        return self._note

    @Property(ScriptSounds, constant=True)
    def sounds(self) -> ScriptSounds:
        """The sounds in that note."""
        return self._sounds

    @Property(UnusualWordsBridge, constant=True)
    def words(self) -> UnusualWordsBridge:
        """Names and unusual words, and how they are said."""
        return self._said

    @Property(NewcomerBridge, constant=True)
    def newcomer(self) -> NewcomerBridge:
        """Somebody who says a line and is not in the cast yet."""
        return self._newcomer

    # ---- the current line ----

    @Property(str, notify=changed)
    def current(self) -> str:
        """Id of the line that was chosen last."""
        return self._current

    def _go(self, line: str, *, note: bool, arrive: bool = False) -> None:
        self._current = line
        self._text.mark(line)
        self._note.show(OpenNote(NoteKind.LINE, line) if note else None)
        self.changed.emit()
        if arrive:
            self._scrolled.pop(self.index, None)
            self._settled = False
            self.arrived.emit()
        else:
            box = self._text.box(line)
            self.reveal.emit(box.top(), box.bottom())

    @Slot(str)
    def choose(self, line: str) -> None:
        """Open the note of a line that was clicked."""
        if line:
            self._current = line
            self._text.mark(line)
            self._note.show(OpenNote(NoteKind.LINE, line))
            self.changed.emit()

    @Slot(str)
    def reach(self, line: str) -> None:
        """Make a line the current one, without opening its note."""
        if self.view.segment(line):
            self._current = line
            self._text.mark(line)
            self.changed.emit()

    @Property(str, notify=changed)
    def yes(self) -> str:
        """What to say to the current line if it is to be checked: "Yes, Mrs. Umney"."""
        segment = self.view.segment(self._current)
        return f"Yes, {self.voice}" if segment and needs_check(segment) and self.voice else ""

    @Property(str, notify=changed)
    def voiceId(self) -> str:  # noqa: N802
        """Who says the current line, if we know them."""
        segment = self.view.segment(self._current)
        known = segment and self.view.cast and self.view.cast.get(segment.speaker)
        return known.id if known else ""

    @Property(str, notify=changed)
    def voice(self) -> str:
        """Their name."""
        cast, speaker = self.view.cast, self.voiceId
        return name_of(cast, speaker) if cast and speaker else ""

    @Slot()
    def copy(self) -> None:
        """Copy the marked words or the line, as they are in the file."""
        self._text.copy()

    @Slot()
    def leave(self) -> None:
        """Esc: let go of the marked words, or else close the open note."""
        if self._text.selection:
            self._text.clear()
        elif self._note.kind:
            self._note.show(None)

    @Slot(str)
    def visit(self, line: str) -> None:
        """Go to a line with the keyboard. An open note comes along."""
        if self.view.segment(line):
            self._go(line, note=bool(self._note.kind))

    @Slot(int)
    @Slot(int, bool)
    def stepToCheck(self, direction: int, note: bool = False) -> None:  # noqa: N802
        """Go to the next line to check, or with -1 to the one before."""
        if self.view.script:
            found = neighbour_to_check(self.view.script.segments, self._current or None, direction)
            if found:
                self._go(found.id, note=note or bool(self._note.kind))

    @Slot()
    def edit(self) -> None:
        """Open the note of the current line, and start with who speaks."""
        if self._current:
            self._go(self._current, note=True)
            self.speakerWanted.emit()

    @Slot()
    def confirm(self) -> None:
        """Say that the current line is with the right voice, and go on to the next to check."""
        segment = self.view.segment(self._current)
        if segment:
            self.edits.change_segment(segment, SegmentPatch(speaker=segment.speaker))
            self.stepToCheck(1)

    def ask_who(self, segment: Segment) -> None:
        """Ask for somebody new who says a line."""
        self._newcomer.begin(segment.id, self.view.words(segment.start, segment.end))

    def _welcome(self, character: str) -> None:
        cast, place = self.book.cast.value, Place("book", self.book.id, Section.CAST, character)
        name = name_of(cast, character) if cast else "Somebody new"
        self.hub.notices.tell(
            f"{name} is in the cast now.",
            "Open the voice",
            lambda: self.hub.navigation.go(place),
        )

    @Slot()
    def giveToNewcomer(self) -> None:  # noqa: N802
        """Give the current line to somebody who is not in the cast yet."""
        segment = self.view.segment(self._current)
        if segment:
            self.ask_who(segment)

    @Slot()
    def closeNote(self) -> None:  # noqa: N802
        """Close the note that is open."""
        self._note.show(None)

    @Slot(str, str)
    def openNote(self, kind: str, note: str) -> None:  # noqa: N802
        """Open the note of a scene, a sound or a line."""
        self._note.show(OpenNote(NoteKind(kind), note))

    @Slot()
    def newSound(self) -> None:  # noqa: N802
        """Add a sound: at the marked words, or somewhere in the current line."""
        marked = self._text.selection
        words = whole_words(self.view.words_of_file, marked) if marked else None
        line = self._text.lineOf(words.start) if words else self._current
        if line:
            self._text.clear()
            self._note.show(OpenNote(NoteKind.NEW, line, words))

    # ---- where the page is ----

    @Slot(float)
    def remember(self, top: float) -> None:
        """Remember how far the page is scrolled, for when somebody comes back to it."""
        if self._settled:
            self._scrolled[self.index] = top

    @Slot(float, result=float)
    def arrival(self, height: float) -> float:
        """Return where a page of this height should begin, now that a chapter shows.

        It is measured from the top of the text, like everything about the page.
        """
        self._settled = True
        if self.index in self._scrolled or not self._current:
            return self._scrolled.get(self.index, _THE_TOP)
        box = self._text.box(self._current)
        return box.center().y() - height / 2

    # ---- hearing ----

    @Slot(str)
    def hear(self, line: str) -> None:
        """Play a line as it will sound in the book, or pause it."""
        segment = self.view.segment(line)
        if segment:
            self.hub.loudspeaker.toggle(line_track(self.book.id, self.index, segment))

    @Property(str, notify=changed)
    def lineTrack(self) -> str:  # noqa: N802
        """Id of the sound of the current line."""
        segment = self.view.segment(self._current)
        return line_track(self.book.id, self.index, segment).id if segment else ""
