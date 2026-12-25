"""How a voice changes in the course of the book."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.editing.characters import (
    add_phase,
    change_phase,
    place_of_phase,
    remove_phase,
)
from recitara.contract.editing.phases import chapter_start, later_phase
from recitara.contract.wording.format import chapter_name
from recitara.desktop.bridge.document import Document
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.model.engines import automatic_engine
from recitara.desktop.model.stretches import as_drawn
from recitara.desktop.model.typeset import typeset
from recitara.domain.book import Chapter, ParagraphKind
from recitara.domain.cast import VoicePhase
from recitara.domain.engine import EngineInfo

if TYPE_CHECKING:
    from recitara.desktop.bridge.character import CharacterBridge

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_GLIMPSE = 60


@QmlElement
@QmlUncreatable("The panel of a character has one.")
class TimelineBridge(QObject):
    """The stretches of the book in which the open character sounds the same."""

    changed = Signal()

    def __init__(self, person: CharacterBridge) -> None:
        super().__init__(person)
        self._person = person
        self._text: Document[Chapter] | None = None
        self._paragraphs: tuple[Chapter | None, list[dict[str, Any]]] = (None, [])
        person.changed.connect(self._renew)

    def _renew(self) -> None:
        self._fetch_text()
        self.changed.emit()

    def _fetch_text(self) -> None:
        """Have the chapter at hand in which the open stretch begins, for its paragraphs."""
        phase = self._phase
        wanted = self._person.book.chapter(phase.chapter) if phase else None
        if wanted is self._text:
            return
        if self._text:
            self._text.changed.disconnect(self.changed)
        self._text = wanted
        if wanted:
            wanted.changed.connect(self.changed)
            wanted.want()

    @property
    def _phase(self) -> VoicePhase | None:
        character, index = self._person.character, self._person.phase
        return character.phases[index] if character and index is not None else None

    # ---- the line ----

    @Property("QVariantList", notify=changed)
    def stretches(self) -> list[dict[str, Any]]:
        """Their names, where they are drawn, and whether one glides into the next."""
        stretches = self._person.stretches
        return [
            {
                "label": stretch.label,
                "start": start,
                "width": width,
                "depth": n / max(1, len(stretches) - 1),
                "glides": n + 1 < len(stretches) and stretches[n + 1].glide,
            }
            for n, (stretch, (start, width)) in enumerate(
                zip(stretches, as_drawn(stretches), strict=True)
            )
        ]

    @Property(int, notify=changed)
    def open(self) -> int:
        """The stretch the panel is about."""
        return self._person.position

    @Property("QVariantList", notify=changed)
    def ticks(self) -> list[float]:
        """Where chapters begin."""
        chapters = self._person.book.chapters.value or []
        return [chapter_start(chapters, chapter.index) for chapter in chapters]

    @Slot(int)
    def turnTo(self, position: int) -> None:  # noqa: N802
        """Look at another stretch."""
        self._person.turn_to(position)

    # ---- the beginning of the open stretch ----

    @Property("QVariantMap", notify=changed)
    def phase(self) -> dict[str, Any]:
        """``label``, ``chapter``, ``paragraph``, ``glide``, ``opening``; empty for "At first"."""
        phase = self._phase
        if phase is None:
            return {}
        opening = phase.chapter == 0 and phase.paragraph == 0
        known = phase.model_dump(include={"label", "chapter", "paragraph", "glide"})
        return {**known, "opening": opening}

    @Property("QVariantList", notify=changed)
    def chapters(self) -> list[dict[str, Any]]:
        """Where it could begin."""
        chapters = self._person.book.chapters.value or []
        return [{"value": c.index, "text": chapter_name(c.title, c.index)} for c in chapters]

    @Property("QVariantList", notify=changed)
    def paragraphs(self) -> list[dict[str, Any]]:
        """The paragraphs of that chapter, by their first words."""
        chapter = self._text.value if self._text else None
        if chapter is None:
            phase = self._phase
            return [{"value": phase.paragraph, "text": "…"}] if phase else []
        if self._paragraphs[0] is not chapter:
            listed = [
                {"value": p.index, "text": typeset(chapter.text[p.start : p.end][:_GLIMPSE])}
                for p in chapter.paragraphs
                if p.kind is not ParagraphKind.BREAK
            ]
            self._paragraphs = (chapter, listed)
        return self._paragraphs[1]

    @property
    def _engine(self) -> EngineInfo | None:
        engines = self._person.hub.services.engines.value or []
        used = next((e for e in engines if e.info.id == self._person.engine), None)
        found = used or automatic_engine(engines)
        return found.info if found else None

    @Property(bool, notify=changed)
    def canGlide(self) -> bool:  # noqa: N802
        """Whether the engine can lead one voice into another."""
        return self._engine is None or self._engine.capabilities.voice_blending

    @Property(str, notify=changed)
    def glideNote(self) -> str:  # noqa: N802
        """What happens if it cannot."""
        phase = self._phase
        if self._engine is None or self.canGlide or phase is None:
            return ""
        how = (
            "The voice will switch in one step, about half way."
            if phase.glide
            else "The voice switches in one step."
        )
        return (
            f"{self._engine.name} cannot mix its voices, so there is no gradual way from one to "
            f"the other. {how}"
        )

    # ---- changing it ----

    @Slot()
    def add(self) -> None:
        """Let the voice change later in the book."""
        character = self._person.character
        if character:
            later = later_phase(character, self._person.book.chapters.value or [])
            self._person.save(add_phase(later))
            self._person.turn_to(len(self._person.stretches) - 1)

    @Slot(str)
    def rename(self, label: str) -> None:
        """Give the open stretch another name."""
        if label.strip():
            self._change(label=label.strip())

    @Slot(int)
    def beginInChapter(self, chapter: int) -> None:  # noqa: N802
        """Let it begin with another chapter."""
        self._change(chapter=chapter, paragraph=0)

    @Slot(int)
    def beginAtParagraph(self, paragraph: int) -> None:  # noqa: N802
        """Let it begin with another paragraph of its chapter."""
        self._change(paragraph=paragraph)

    @Slot(bool)
    def setGlide(self, glide: bool) -> None:  # noqa: N802
        """Let the voice get there gradually, or suddenly."""
        self._change(glide=glide)

    def _change(self, **changes: object) -> None:
        phase, index = self._phase, self._person.phase
        if phase is None or index is None or phase.model_copy(update=changes) == phase:
            return
        moved = phase.model_copy(update=changes)
        self._person.save(change_phase(index, **changes))
        character = self._person.character
        if character:
            # It may have overtaken others, and the voice "At first" may have come or gone.
            first = len(self._person.stretches) - len(character.phases)
            self._person.turn_to(place_of_phase(character.phases, moved) + first)

    @Slot()
    def remove(self) -> None:
        """Let the voice go on as before."""
        if self._person.phase is not None:
            self._person.save(remove_phase(self._person.phase))
            self._person.turn_to(0)
