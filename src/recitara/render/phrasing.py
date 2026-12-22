"""How two neighbouring utterances hang together: what pauses and melody depend on."""

from recitara.domain.book import Chapter
from recitara.domain.script import SegmentKind
from recitara.render.utterances import Utterance

_CLOSERS = "”’\"')]} \t\n\r\u00a0"
_FINAL = ".!?…"


def last_mark(text: str) -> str:
    """Return the last punctuation mark, or a space if the text just stops."""
    bare = text.rstrip(_CLOSERS)
    if bare.endswith(("...", ". . .")):
        return "…"
    return bare[-1] if bare and not bare[-1].isalnum() else " "


def is_tag(chapter: Chapter, before: Utterance, this: Utterance) -> bool:
    """Whether ``this`` says who spoke ``before``: “Go,” said he. “Go!” cried the ghost.

    The page tells us: after such speech there is a comma, or no capital letter follows.
    """
    if before.paragraph != this.paragraph:
        return False
    if before.kind is not SegmentKind.DIALOGUE or this.kind is not SegmentKind.NARRATION:
        return False
    follows = chapter.slice(this.start, this.end).lstrip()
    return last_mark(chapter.slice(before.start, before.end)) == "," or follows[:1].islower()


def goes_on(chapter: Chapter, this: Utterance, after: Utterance) -> bool:
    """Whether one sentence was too long for one take, and ``after`` is the rest of it."""
    return (
        this.paragraph == after.paragraph
        and this.kind == after.kind
        and this.speaker == after.speaker
        and last_mark(chapter.slice(this.start, this.end)) not in _FINAL
        and not chapter.slice(this.start, this.end).rstrip(" \t").endswith("\n")
    )
