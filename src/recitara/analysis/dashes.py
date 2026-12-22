"""Speech marked by a dash: French, Spanish, Russian, Joyce.

A dash opens the speech but nothing closes it, so the narrator's words in between are told
apart by a second dash or, where even that is missing, by a speech verb.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass, replace

from recitara.analysis.lexicon import SPEECH_VERB
from recitara.analysis.tags import ANY_SPEECH_VERB
from recitara.domain.script import SegmentKind

_NAME = r"[^\W\d_a-z]\w+(?:\s[^\W\d_a-z]\w+)?"
_SPEAKER = rf"(?:he|she|they|I|we|the\s+\w+|(?:(?:Mrs?|Miss|Dr|Sir)\.?\s)?{_NAME})"
_UNQUOTED_TAG = re.compile(
    # "— Yes, said Stephen, I do." Nothing but the verb tells the tag from the speech.
    rf"[,!?…]\s+(?P<tag>(?:(?i:{ANY_SPEECH_VERB.pattern})"
    rf"(?:(?:-t)?-(?:il|elle|ils|elles|je|on)\b|\s+{_SPEAKER}\b)"
    rf"|{_SPEAKER}\s+(?:{SPEECH_VERB.pattern}))[^,.;:!?—–]*[,.;:!?]?)"
)
_TAG_AFTER_DASH = re.compile(rf"\W*(?:\w+\W+){{0,2}}?(?:{ANY_SPEECH_VERB.pattern})", re.IGNORECASE)
_INNER_DASH = re.compile(
    r"(?<=[\s,.!?…])(?:[—–―]|--)(?=\s*\w)|(?<=[\w,.!?…])(?:[—–―]|--)(?=[\s.,;:])"
)


@dataclass(frozen=True, slots=True)
class Cut:
    """A piece in the making, with offsets into its paragraph."""

    start: int
    end: int
    kind: SegmentKind
    continues: bool = False


def take_punctuation(text: str, end: int, limit: int) -> int:
    """Punctuation glued to the closing mark belongs to the speech: ``“Yes”, said he``."""
    while end < limit and not text[end].isspace() and not text[end].isalnum():
        if text[end] in "([{“‘«\"'":
            break
        end += 1
    return end


def split_dashed(text: str) -> list[Cut]:
    """Split a paragraph that a dash marks as speech: ``—No sé —dijo él—. Quizá.``"""
    lead = re.match(r"\s*(?:[—–―]|--)\s*", text)
    inner_dashes = [m.start() for m in _INNER_DASH.finditer(text, lead.end() if lead else 0)]
    cuts: list[Cut] = []
    position = 0
    in_tag = False
    for border in [*inner_dashes, len(text)]:
        if border < position:
            continue
        if in_tag:  # this dash gives the word back, and closes the tag it belongs to
            end = take_punctuation(text, border, len(text))
            cuts.append(Cut(position, end, SegmentKind.NARRATION))
            position, in_tag = end, False
        else:
            cuts += _split_unquoted_tag(text, position, border)
            position = border
            in_tag = _TAG_AFTER_DASH.match(text, border) is not None
    cuts.append(Cut(position, len(text), SegmentKind.DIALOGUE))
    return _joined(cuts)


def _split_unquoted_tag(text: str, start: int, end: int) -> list[Cut]:
    cuts: list[Cut] = []
    position = start
    for match in _UNQUOTED_TAG.finditer(text, start, end):
        cuts.append(Cut(position, match.start("tag"), SegmentKind.DIALOGUE))
        cuts.append(Cut(match.start("tag"), match.end("tag"), SegmentKind.NARRATION))
        position = match.end("tag")
    cuts.append(Cut(position, end, SegmentKind.DIALOGUE))
    return cuts


def _joined(cuts: Iterable[Cut]) -> list[Cut]:
    """Join neighbours of the same kind."""
    result: list[Cut] = []
    for cut in cuts:
        if result and result[-1].kind is cut.kind:
            result[-1] = replace(result[-1], end=cut.end)
        else:
            result.append(cut)
    return result
