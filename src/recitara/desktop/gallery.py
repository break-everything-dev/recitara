"""Shows every control in every state: ``python -m recitara.desktop.gallery``.

Look here before building one of your own, and look at it after changing one.
"""

import argparse
import sys

from PySide6.QtCore import QObject, Slot
from PySide6.QtQml import QmlElement, QQmlEngine
from PySide6.QtQuick import QQuickItem, QQuickWindow

from recitara.contract.editing.lines import TextRange
from recitara.desktop.bridge.appearance import Appearance
from recitara.desktop.bridge.books import binding_of
from recitara.desktop.bridge.notices import Notices
from recitara.desktop.bridge.prose import ProseText
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.engine import UI_FOLDER, load, make_engine
from recitara.desktop.model.voice_colour import VoiceColour
from recitara.domain.book import Chapter, Emphasis, Paragraph, ParagraphKind, SourceRef
from recitara.domain.evidence import Basis
from recitara.domain.script import ChapterScript, Segment, SegmentKind, SoundCue

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_TITLES = (
    ("Emma", "Jane Austen"),
    ("The Canterville Ghost", "Oscar Wilde"),
    ("Middlemarch", "George Eliot"),
    ("The War of the Worlds", "H. G. Wells"),
    ("Frankenstein; Or, The Modern Prometheus", "Mary Wollstonecraft Shelley"),
    ("The Strange Case of Dr Jekyll and Mr Hyde", "Robert Louis Stevenson"),
    ("Dracula", "Bram Stoker"),
    ("Persuasion", "Jane Austen"),
)

_PAGE = (
    ("heading", "narrator", "The Marks of the Script"),
    ("body", "narrator", "The narrator has no pen, and an owl hooted"),
    ("", "a", '"but the first voice has one,"'),
    ("", "narrator", "said somebody."),
    ("body", "b", '"The next twelve have a dashed line--like this one."'),
    ("", "c", '"Then come dots,"'),
    ("", "d", '"and at last two lines."'),
    ("", "e", '"This one the reading was not sure about."'),
    ("break", "", "* * *"),
    ("body", "f", '"These words are being spoken now, and this line is the current one."'),
    ("verse", "narrator", "Verse keeps its lines\nand stands a little to the right."),
)
_PENS = {
    "a": VoiceColour(28, "solid"),
    "b": VoiceColour(250, "dashed"),
    "c": VoiceColour(150, "dotted"),
    "d": VoiceColour(318, "double"),
    "e": VoiceColour(85, "solid"),
    "f": VoiceColour(195, "solid"),
}


def sample_page(appearance: Appearance, parent: QObject | None = None) -> ProseText:
    """Set a page with everything on it that a script can have."""
    text, paragraphs, segments = "", list[Paragraph](), list[Segment]()
    for kind, speaker, words in _PAGE:
        text += "\n\n" if kind and text else " " if text else ""
        start, text = len(text), text + words
        if kind:
            source = SourceRef(file="sample", line=1)
            here = Paragraph(
                index=len(paragraphs), start=start, end=0, kind=ParagraphKind(kind), source=source
            )
            paragraphs.append(here)
        paragraphs[-1] = paragraphs[-1].model_copy(update={"end": len(text)})
        if speaker:
            line = Segment(
                id=f"line-{len(segments)}",
                start=start,
                end=len(text),
                paragraph=len(paragraphs) - 1,
                kind=SegmentKind.NARRATION,
                speaker=speaker,
                speaker_basis=Basis.INFERRED,
                speaker_confidence=0.3 if speaker == "e" else 1,
            )
            segments.append(line)

    def place(words: str) -> TextRange:
        return TextRange(text.index(words), text.index(words) + len(words))

    owl, slanted = place("an owl hooted"), place("not sure")
    chapter = Chapter(
        index=0,
        title="",
        text=text,
        paragraphs=tuple(paragraphs),
        emphasis=(Emphasis(start=slanted.start, end=slanted.end),),
    )
    cue = SoundCue(id="owl", at=owl.start, until=owl.end, sound="owl")
    page = ProseText(appearance, parent)
    script = ChapterScript(chapter=0, segments=tuple(segments), cues=(cue,))
    page.show(chapter, script, _PENS, lambda segment: segment.speaker)
    page.hear(place("being spoken now"))
    page.mark(next(s.id for s in segments if s.speaker == "f"))
    return page


@QmlElement
@QmlUncreatable("Only for the gallery.")
class GalleryBridge(QObject):
    """What the gallery needs from Python."""

    def __init__(self, appearance: Appearance, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._notices = Notices(self)
        self._prose = sample_page(appearance, self)

    @Property(ProseText, constant=True)
    def prose(self) -> ProseText:
        """A page of a script."""
        return self._prose

    @Property(Notices, constant=True)
    def notices(self) -> QObject:
        """Messages, to try them out."""
        return self._notices

    @Property("QVariantList", constant=True)
    def covers(self) -> list[dict[str, object]]:
        """Books that have no cover."""
        return [{"binding": binding_of(title), "author": author} for title, author in _TITLES]

    @Slot(bool)
    def tell(self, problem: bool) -> None:
        """Say something in the corner."""
        if problem:
            self._notices.problem("The disk is full. Free some space and start again.")
        else:
            self._notices.tell("“Emma” is in the trash folder.", "Take it back", lambda: None)


def show_in(window: QQuickWindow, engine: QQmlEngine) -> None:
    """Lay the gallery over a window. For pictures."""
    bridge = GalleryBridge(Appearance.create(engine), window)
    page = load(engine, UI_FOLDER / "pages" / "GalleryPage.qml", {"bridge": bridge})
    assert isinstance(page, QQuickItem)
    root = window.contentItem()
    page.setParent(window)
    page.setParentItem(root)
    page.setZ(10)

    def fill() -> None:
        page.setSize(root.size())

    root.widthChanged.connect(fill)
    root.heightChanged.connect(fill)
    fill()


def main() -> int:
    """Open the gallery in a window of its own."""
    from recitara.desktop.app import make_application
    from recitara.desktop.preferences import PreferenceStore, ThemeChoice

    parser = argparse.ArgumentParser(description="Every control of the window.")
    parser.add_argument("--theme", choices=[t.value for t in ThemeChoice], default="system")
    options = parser.parse_args()
    app = make_application(sys.argv[:1])
    app.setQuitOnLastWindowClosed(True)
    preferences = PreferenceStore()
    preferences.value = preferences.value.model_copy(update={"theme": ThemeChoice(options.theme)})
    appearance = Appearance(preferences)
    engine = make_engine()
    window = QQuickWindow()
    window.setTitle("Gallery – Recitara")
    window.resize(1200, 860)
    show_in(window, engine)
    window.show()
    code = app.exec()
    window.deleteLater()
    del appearance
    return code


if __name__ == "__main__":
    sys.exit(main())
