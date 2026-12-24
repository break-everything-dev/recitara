"""The chapter of the script that is on the page, as its notes and margins see it."""

from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.prose import ProseText
from recitara.desktop.model.script_notes import NoteKind, OpenNote, scene_anchor
from recitara.desktop.model.typeset import typeset
from recitara.domain.book import Chapter
from recitara.domain.cast import Cast
from recitara.domain.script import ChapterScript, Segment
from recitara.domain.settings import ProductionSettings


class ScriptInView:
    """Text, script and cast that belong together. Nothing is there until all three are."""

    def __init__(self, book: OpenBook, text: ProseText) -> None:
        self._book = book
        self._text = text
        self.chapter: Chapter | None = None
        self.script: ChapterScript | None = None
        self.cast: Cast | None = None

    def show(self, chapter: Chapter, script: ChapterScript, cast: Cast) -> None:
        """Take the place of what was there before."""
        self.chapter, self.script, self.cast = chapter, script, cast

    def clear(self) -> None:
        """Another chapter is on its way."""
        self.chapter = self.script = None

    @property
    def settings(self) -> ProductionSettings | None:
        """How the book is made."""
        project = self._book.project.value
        return project.settings if project else None

    @property
    def words_of_file(self) -> str:
        """The words of the chapter, as they are in the file."""
        return self.chapter.text if self.chapter else ""

    def words(self, start: int, end: int) -> str:
        """Return words of the chapter as they look on the page."""
        text = self.words_of_file
        return typeset(text[start:end], text[start - 1] if start else "")

    def segment(self, line: str) -> Segment | None:
        """Return a line of the script by its id."""
        segments = self.script.segments if self.script else ()
        return next((segment for segment in segments if segment.id == line), None)

    def title_of(self, chapter: int) -> str:
        """Return the title of a chapter."""
        chapters = self._book.chapters.value or []
        return next((c.title for c in chapters if c.index == chapter), "")

    def top_of(self, note: OpenNote) -> float:
        """Return the height of the line that a note belongs to."""
        script, page = self.script, self._text.page
        if script is None or page is None:
            return 0.0
        if note.words:
            return page.top_of(note.words.start)
        line = note.id
        if note.kind is NoteKind.CUE:
            return page.top_of(next((c.at for c in script.cues if c.id == note.id), 0))
        if note.kind is NoteKind.SCENE:
            scene = next((s for s in script.scenes if s.id == note.id), None)
            line = scene_anchor(script, scene) if scene else ""
        segment = self.segment(line)
        return page.top_of(segment.start) if segment else 0.0
