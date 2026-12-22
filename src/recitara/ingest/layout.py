"""Which line breaks in a hard-wrapped file are meant, and which are just the margin."""

import re
from dataclasses import dataclass
from itertools import pairwise

from recitara.domain.book import ParagraphKind

_BREAK = re.compile(r"(?:[*•·~⁂#]\s*){3,}|⁂|[-_=—]{3,}|(?:- ){2,}-")
_SALUTATION = re.compile(r"_?(My )?(Dear|Dearest|DEAR)\b[^.!?]{0,50}(?<=[,:—-])_?")
_SIGN_OFF = re.compile(
    r"\b(yours|sincerely|faithfully|truly|affectionately)\b[^.!?]{0,30}[,—-]?$|"
    r"^Your .{0,40}\b(friend|servant|brother|sister|son|daughter)\b",
    re.I,
)
_OPENERS = "\"“‘'_(["


@dataclass(frozen=True)
class Line:
    """A line of the source file and its 1-based number."""

    number: int
    text: str


def is_break(text: str) -> bool:
    """A scene break such as ``* * *``."""
    return bool(_BREAK.fullmatch(text.strip()))


def wrap_width(lines: list[str]) -> int:
    """The margin the file was wrapped at: nearly every line is shorter than this."""
    lengths = sorted(len(line.strip()) for line in lines if line.strip())
    return lengths[int(len(lengths) * 0.95)] if lengths else 0


def arrange(lines: list[Line], width: int) -> tuple[str, ParagraphKind]:
    """Join the lines of one blank-line-delimited group into a paragraph."""
    texts = [line.text.strip() for line in lines]
    if len(texts) == 1:
        return texts[0], ParagraphKind.BREAK if is_break(texts[0]) else ParagraphKind.BODY
    # A break is deliberate if the next word would have fitted on the line.
    # With only two lines there is little evidence, so ask for more room to spare.
    limit = width * (0.6 if len(texts) == 2 else 0.75)
    early = [len(here) + 1 + len(after.split()[0]) <= limit for here, after in pairwise(texts)]
    indented = all(line.text[:1].isspace() for line in lines)
    capitals = sum(t.lstrip(_OPENERS)[:1].isupper() for t in texts) / len(texts)
    keep = sum(early) >= 0.8 * len(early) or (indented and capitals >= 0.8)
    letter = bool(_SALUTATION.fullmatch(texts[0]) or any(_SIGN_OFF.search(t) for t in texts))
    if not keep:
        return _unwrap(texts), ParagraphKind.BODY
    if letter and len(texts) <= 8:
        return "\n".join(texts), ParagraphKind.LETTER
    verse = len(texts) >= 3 and capitals >= 0.7 and (indented or len(texts) >= 4)
    return "\n".join(texts), ParagraphKind.VERSE if verse else ParagraphKind.BODY


def _unwrap(texts: list[str]) -> str:
    """Line break becomes a space, except after a dash or hyphen that the margin split."""
    joined = texts[0]
    for text in texts[1:]:
        glued = re.search(r"\w(-|--|—)$", joined) and text[:1].islower()
        joined += ("" if glued else " ") + text
    return joined
