"""Plays the chapters of a book one after the other, and knows where somebody stopped."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Signal

from recitara.contract.projects import ChapterInfo, ProjectDetail
from recitara.contract.wording.format import chapter_name
from recitara.desktop.bridge.link import Link
from recitara.desktop.bridge.loudspeaker import Loudspeaker, Track
from recitara.desktop.places import Heard, PlaceStore

if TYPE_CHECKING:
    from recitara.client import Client

_SAVE_EVERY_S = 10.0
_NEAR_THE_END_S = 5.0
_AGAIN_S = 3.0
"""Going back starts the chapter anew after this; before, it leads to the one before."""


def chapter_track_id(book: str, index: int) -> str:
    """Return the id of the track of a chapter."""
    return f"chapter {book} {index}"


@dataclass(frozen=True)
class Recording:
    """A book as far as it is recorded."""

    book: str
    title: str
    author: str
    chapters: tuple[ChapterInfo, ...]

    @classmethod
    def of(cls, project: ProjectDetail, chapters: Iterable[ChapterInfo]) -> Recording:
        """Take what can be heard from everything that is known about a book."""
        metadata = project.metadata
        return cls(project.id, metadata.title, metadata.author, _heard(chapters))

    def chapter(self, index: int) -> ChapterInfo | None:
        """Return a chapter by its index."""
        return next((c for c in self.chapters if c.index == index), None)

    def beside(self, index: int, step: int) -> ChapterInfo | None:
        """Return the recorded chapter before or after another one."""
        if step > 0:
            return next((c for c in self.chapters if c.index > index), None)
        return next((c for c in reversed(self.chapters) if c.index < index), None)


def _heard(chapters: Iterable[ChapterInfo]) -> tuple[ChapterInfo, ...]:
    return tuple(c for c in chapters if c.has_audio and not c.excluded)


class Audiobook(QObject):
    """There is one for the window, so that a book plays on whatever page is open."""

    changed = Signal()
    """Another chapter plays, or none."""

    def __init__(self, link: Link, loudspeaker: Loudspeaker, places: PlaceStore) -> None:
        super().__init__(loudspeaker)
        self._link = link
        self._speaker = loudspeaker
        self._places = places
        self.recording: Recording | None = None
        self.index = 0
        """The chapter that plays, or played last."""
        self._at = 0.0
        self._saved = 0.0
        self._on = False
        loudspeaker.moved.connect(self._moved)
        loudspeaker.changed.connect(self._speaker_changed)

    @property
    def on(self) -> bool:
        """Whether a chapter is what the loudspeaker plays, or has paused."""
        return self.recording is not None and self._speaker.track == chapter_track_id(
            self.recording.book, self.index
        )

    def place(self, book: str) -> Heard | None:
        """Return where somebody is in a book, or was when they last heard it."""
        return self._places.of(book)

    def toggle(self, recording: Recording, index: int) -> None:
        """Play a chapter, or pause it if it is the one playing."""
        if self._speaker.track == chapter_track_id(recording.book, index):
            self._speaker.playOrPause()
        else:
            self.play(recording, index)

    def play(self, recording: Recording, index: int, start: float | None = None) -> None:
        """Play a chapter, from ``start`` seconds on or from where somebody stopped."""
        chapter = recording.chapter(index)
        if chapter is None:
            return
        if start is None:
            start = self.start_of(recording.book, chapter)
        self._keep_place()
        self.recording, self.index = recording, index
        self._at = self._saved = start
        book = recording.book
        self._places.remember(book, index, start)

        def where(client: Client) -> Path:
            return Path(client.audio(book, index).path)

        track = Track(
            id=chapter_track_id(book, index),
            make=where,
            title=chapter_name(chapter.title, index),
            on_end=lambda: self._go_on(recording, index),
            book=book,
            of=recording.title,
            version=str(chapter.duration_s),
        )
        self._speaker.play(track, start)

    def start_of(self, book: str, chapter: ChapterInfo) -> float:
        """Return where to begin with a chapter: at its beginning, unless it was interrupted."""
        place = self._places.of(book)
        if place is None or place.chapter != chapter.index:
            return 0.0
        ended = place.seconds > (chapter.duration_s or 0) - _NEAR_THE_END_S
        return 0.0 if ended else place.seconds

    def beside(self, step: int) -> ChapterInfo | None:
        """Return the chapter before or after the one that plays."""
        return self.recording.beside(self.index, step) if self.recording else None

    def go(self, step: int) -> None:
        """Go to the next chapter, or back: first to the beginning of this one."""
        if self.recording is None or not self.on:
            return
        if step < 0 and (self._speaker.position > _AGAIN_S or self.beside(-1) is None):
            self._speaker.seek(0)
        elif chapter := self.beside(step):
            self.play(self.recording, chapter.index, 0.0)

    def _go_on(self, recording: Recording, index: int) -> None:
        """Play what comes next. It may have been recorded while this chapter was heard."""

        def then(chapters: list[ChapterInfo]) -> None:
            if self._speaker.track:
                return  # Somebody was faster and plays something else.
            now = Recording(recording.book, recording.title, recording.author, _heard(chapters))
            following = now.beside(index, 1)
            if following:
                self.play(now, following.index, 0.0)
            else:
                self._places.forget(recording.book)

        self._link.ask(lambda client: client.chapters(recording.book), then)

    # ---- remembering ----

    def _moved(self) -> None:
        if self.on and self._speaker.state in {"playing", "paused"}:
            self._at = self._speaker.position
            if abs(self._at - self._saved) >= _SAVE_EVERY_S:
                self._keep_place()

    def _speaker_changed(self) -> None:
        if self._speaker.state in {"paused", "idle"} or (self._on and not self.on):
            self._keep_place()
        if self.on != self._on:
            self._on = self.on
        self.changed.emit()

    def _keep_place(self) -> None:
        if self.recording and self._at != self._saved:
            self._saved = self._at
            self._places.remember(self.recording.book, self.index, self._at)
