"""What an engine is told about the text around a line, so that it says it in context."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from recitara.domain.book import Chapter, ParagraphKind
from recitara.domain.cast import NARRATOR_ID
from recitara.domain.script import SegmentKind
from recitara.render.utterances import Utterance

_CONTEXT_CHARS = 200


@dataclass(frozen=True, slots=True)
class Context:
    """The text before and after an utterance, in spoken form."""

    before: str = ""
    after: str = ""


def plan_contexts(
    chapter: Chapter, utterances: Sequence[Utterance], to_spoken: Callable[[str], str]
) -> list[Context]:
    """Return the context of every utterance, in order.

    The narrator reads the page, so the page is the context, words in quotation marks
    included: “Go,” said he, “and hurry!” is one sentence, whoever says its parts. A
    character does not say what others say, so only its own line right before or after
    counts. A heading stands alone, and nothing leads across one.
    """
    contexts: list[Context] = []
    for index, this in enumerate(utterances):
        if this.kind is SegmentKind.HEADING:
            contexts.append(Context())
            continue
        if this.speaker == NARRATOR_ID:
            before, after = _page_around(chapter, this)
        else:
            before = _own(chapter, utterances[index - 1], this) if index else ""
            following = utterances[index + 1] if index + 1 < len(utterances) else None
            after = _own(chapter, following, this) if following else ""
        contexts.append(Context(to_spoken(_tail(before)), to_spoken(_head(after))))
    return contexts


def _page_around(chapter: Chapter, this: Utterance) -> tuple[str, str]:
    walls = (ParagraphKind.HEADING, ParagraphKind.BREAK)
    solid = [p for p in chapter.paragraphs if p.kind in walls]
    first = max((p.end for p in solid if p.end <= this.start), default=0)
    last = min((p.start for p in solid if p.start >= this.end), default=len(chapter.text))
    return chapter.slice(first, this.start), chapter.slice(this.end, last)


def _own(chapter: Chapter, neighbour: Utterance, this: Utterance) -> str:
    same = neighbour.speaker == this.speaker and neighbour.kind == this.kind
    return chapter.slice(neighbour.start, neighbour.end) if same else ""


def _tail(text: str) -> str:
    """Return the last words of ``text``, never starting inside one."""
    if len(text) <= _CONTEXT_CHARS:
        return text
    return text[-_CONTEXT_CHARS:].partition(" ")[2]


def _head(text: str) -> str:
    if len(text) <= _CONTEXT_CHARS:
        return text
    return text[:_CONTEXT_CHARS].rpartition(" ")[0]
