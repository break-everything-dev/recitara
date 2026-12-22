"""Small chapters and scripts for tests, written the way one reads them.

    build("A quiet night.", ["bob:“Who is there?”", " asked Bob."], "* * *")

One argument per paragraph; a list holds the segments of a paragraph. ``name:`` in front
of a segment makes it dialogue.
"""

import re

from recitara.domain.book import Chapter, Paragraph, ParagraphKind, SourceRef
from recitara.domain.delivery import Delivery
from recitara.domain.script import ChapterScript, Scene, Segment, SegmentKind, SoundCue

SOURCE = SourceRef(file="book.txt", line=1)


def build(
    *paragraphs: str | list[str],
    heading: str = "",
    scenes: tuple[Scene, ...] = (),
    cues: dict[str, str] | None = None,
    deliveries: dict[str, Delivery] | None = None,
) -> tuple[Chapter, ChapterScript]:
    text, blocks, segments = "", [], []
    everything = [*([heading] if heading else []), *paragraphs]
    for index, paragraph in enumerate(everything):
        start = len(text)
        kind = ParagraphKind.BODY
        if heading and index == 0:
            kind = ParagraphKind.HEADING
        elif paragraph == "* * *":
            kind = ParagraphKind.BREAK
        for number, part in enumerate([paragraph] if isinstance(paragraph, str) else paragraph):
            who = re.match(r"([a-z]+):(?=“)", part)
            words = part[who.end() :] if who else part
            if kind is not ParagraphKind.BREAK:
                name = f"c0-p{index}-s{number}"
                segments.append(
                    Segment(
                        id=name,
                        start=len(text),
                        end=len(text) + len(words),
                        paragraph=index,
                        kind=SegmentKind.HEADING
                        if kind is ParagraphKind.HEADING
                        else SegmentKind.DIALOGUE
                        if who
                        else SegmentKind.NARRATION,
                        speaker=who[1] if who else "narrator",
                        delivery=(deliveries or {}).get(name, Delivery()),
                    )
                )
            text += words
        blocks.append(Paragraph(index=index, start=start, end=len(text), kind=kind, source=SOURCE))
        text += "\n\n"
    text = text.rstrip("\n")
    mentions = tuple(
        SoundCue(
            id=f"q{i}", at=text.index(words), until=text.index(words) + len(words), sound=sound
        )
        for i, (words, sound) in enumerate((cues or {}).items())
    )
    chapter = Chapter(index=0, title=heading, text=text, paragraphs=tuple(blocks))
    script = ChapterScript(chapter=0, segments=tuple(segments), scenes=scenes, cues=mentions)
    return chapter, script
