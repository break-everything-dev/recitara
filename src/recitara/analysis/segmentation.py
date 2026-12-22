"""Cuts paragraphs into narration and speech without changing a character.

The most important code in this package: a language model may later say *who* speaks a
piece, but it cannot move the borders, so they have to be right here. Pieces are offsets
into ``Chapter.text`` and always cover it completely (see ``verify_coverage``).
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

from recitara.analysis.lexicon import FOREIGN_SPEECH_VERBS, SPEECH_VERB, THOUGHT_VERBS
from recitara.analysis.quotes import (
    Quotation,
    QuoteStyle,
    begins_with_mark,
    detect_style,
    find_quotations,
    first_mark,
    starts_with_dash,
)
from recitara.domain.book import Book, Chapter, Paragraph, ParagraphKind
from recitara.domain.script import Segment, SegmentKind

_LONGEST_UNMARKED_SPEECH = 12
"""Paragraphs a speech may run on for without repeating its opening mark (verse, letters)."""
_SCARE_QUOTE_WORDS = 8
_CLAUSE_END = re.compile(r"[.;!?]|[,:—–]\s")
_SENTENCE_END = re.compile(r"[.;!?…]")
_NAMING = re.compile(
    r"\b(?:called|named|termed|styled|entitled|titled|christened|nicknamed|dubbed|known as|"
    r"words?|names?|titles?|terms?|phrase|motto|inscription|inscribed|marked|labelled|signed|"
    r"of|as|the|a|an|his|her|my|our|their|its)\W*$",
    re.IGNORECASE,
)
_UNQUOTED_TAG = re.compile(
    # "— Yes, said Stephen, I do." Nothing but the verb tells the tag from the speech.
    rf"[,!?…]\s+(?P<tag>(?:said|cried|asked|answered|replied|{FOREIGN_SPEECH_VERBS})"
    r"(?:-t)?(?:-(?:il|elle|ils|elles|je|on)\b|\s+[^\W\d_]+)[^,.;:!?—–]*[,.;:!?]?)",
    re.IGNORECASE,
)
_TAG_AFTER_DASH = re.compile(
    rf"\W*(?:\w+\W+){{0,2}}?(?:{SPEECH_VERB.pattern}|\b(?:{FOREIGN_SPEECH_VERBS})\b)",
    re.IGNORECASE,
)
_INNER_DASH = re.compile(
    r"(?<=[\s,.!?…])(?:[—–―]|--)(?=\s*\w)|(?<=[\w,.!?…])(?:[—–―]|--)(?=[\s.,;:])"
)


@dataclass(frozen=True, slots=True)
class Piece:
    """A stretch of one paragraph that belongs to one voice."""

    paragraph: int
    start: int
    end: int
    kind: SegmentKind
    continues: bool = False
    """The speech began in an earlier paragraph, so the speaker is the same."""

    @property
    def is_spoken(self) -> bool:
        """Speech or a quoted thought, as opposed to narration."""
        return self.kind in (SegmentKind.DIALOGUE, SegmentKind.THOUGHT)


def style_of(book: Book) -> QuoteStyle:
    """Find out how this book marks speech."""
    return detect_style(
        chapter.text[p.start : p.end]
        for chapter in book.chapters
        for p in chapter.paragraphs
        if p.kind not in (ParagraphKind.HEADING, ParagraphKind.BREAK)
    )


def split_chapter(chapter: Chapter, style: QuoteStyle) -> list[Piece]:
    """Split every paragraph of ``chapter`` into pieces, in reading order."""
    pieces: list[Piece] = []
    open_speech = False
    for position, paragraph in enumerate(chapter.paragraphs):
        text = chapter.text[paragraph.start : paragraph.end]
        if paragraph.kind is ParagraphKind.BREAK or not text.strip():
            open_speech = False
            continue
        if paragraph.kind is ParagraphKind.HEADING:
            open_speech = False
            pieces += _placed([_Cut(0, len(text), SegmentKind.HEADING)], text, paragraph)
            continue
        if style.dashes and starts_with_dash(text):
            open_speech = False
            pieces += _placed(_split_dashed(text), text, paragraph)
            continue
        carried = open_speech and _runs_on(chapter, position, style)
        resumed = open_speech and begins_with_mark(text, style)
        inside = carried or _lost_its_opening(text, style)
        quotations = find_quotations(text, style, already_open=inside)
        open_speech = bool(quotations) and not quotations[-1].closed
        if open_speech and not _speech_goes_on(chapter, position, style):
            quotations[-1] = _end_at_tag(text, quotations[-1])
            open_speech = False
        cuts = _split_quoted(text, quotations)
        if (carried or resumed) and cuts and cuts[0].kind is not SegmentKind.NARRATION:
            cuts[0] = replace(cuts[0], continues=True)
        pieces += _placed(cuts, text, paragraph)
    return pieces


def to_segments(chapter: Chapter, pieces: Iterable[Piece]) -> tuple[Segment, ...]:
    """Turn pieces into segments with ids, everything still read by the narrator."""
    segments: list[Segment] = []
    number = 0
    for piece in pieces:
        number = number + 1 if segments and segments[-1].paragraph == piece.paragraph else 0
        segments.append(
            Segment(
                id=f"c{chapter.index}-p{piece.paragraph}-s{number}",
                start=piece.start,
                end=piece.end,
                paragraph=piece.paragraph,
                kind=piece.kind,
            )
        )
    return tuple(segments)


# --- Speech that crosses paragraphs ------------------------------------------------------


def _speech_goes_on(chapter: Chapter, position: int, style: QuoteStyle) -> bool:
    """Whether speech left open in paragraph ``position`` continues in the next one."""
    following = _next_readable(chapter, position)
    if following is None:
        return False
    paragraph = chapter.paragraphs[following]
    text = chapter.text[paragraph.start : paragraph.end]
    return begins_with_mark(text, style) or _runs_on(chapter, following, style)


def _runs_on(chapter: Chapter, position: int, style: QuoteStyle) -> bool:
    """Whether open speech continues into ``position`` although no mark repeats there.

    True only if the closing mark turns up before any opening one. Otherwise the mark was
    simply forgotten and the paragraph is narration.
    """
    for paragraph in chapter.paragraphs[position : position + _LONGEST_UNMARKED_SPEECH]:
        if paragraph.kind in (ParagraphKind.HEADING, ParagraphKind.BREAK):
            return False
        mark = first_mark(chapter.text[paragraph.start : paragraph.end], style)
        if mark is not None:
            return mark[1] == "close"
    return False


def _next_readable(chapter: Chapter, position: int) -> int | None:
    for i in range(position + 1, len(chapter.paragraphs)):
        paragraph = chapter.paragraphs[i]
        if paragraph.kind in (ParagraphKind.HEADING, ParagraphKind.BREAK):
            return None
        if chapter.text[paragraph.start : paragraph.end].strip():
            return i
    return None


def _lost_its_opening(text: str, style: QuoteStyle) -> bool:
    """``Hello," said he.``: the first mark closes something that was never opened."""
    mark = first_mark(text, style)
    return mark is not None and mark[1] == "close" and _tag_follows(text[mark[0] + 1 :]) is not None


def _end_at_tag(text: str, quotation: Quotation) -> Quotation:
    """End speech whose closing mark was forgotten where the narrator demonstrably takes over."""
    for pause in re.finditer(r"[,.!?…—]\s", text[quotation.start :]):
        end = quotation.start + pause.start() + 1
        if re.match(rf"\s+(?:{SPEECH_VERB.pattern})\s+\w", text[end:], re.IGNORECASE):
            return Quotation(quotation.start, end)
    return quotation


# --- One paragraph -----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Cut:
    """A piece in the making, with offsets into its paragraph."""

    start: int
    end: int
    kind: SegmentKind
    continues: bool = False


def _split_quoted(text: str, quotations: Sequence[Quotation]) -> list[_Cut]:
    cuts: list[_Cut] = []
    position = 0
    after_speech = False
    limits = [*(q.start for q in quotations[1:]), len(text)] if quotations else []
    for quotation, limit in zip(quotations, limits, strict=True):
        kind = _kind_of(text, quotation, after_speech=after_speech)
        if kind is SegmentKind.NARRATION:
            continue
        end = _take_punctuation(text, quotation.end, limit)
        if text[position : quotation.start].strip():
            cuts.append(_Cut(position, quotation.start, SegmentKind.NARRATION))
        cuts.append(_Cut(quotation.start, end, kind))
        position, after_speech = end, True
    cuts.append(_Cut(position, len(text), SegmentKind.NARRATION))
    return cuts


def _take_punctuation(text: str, end: int, limit: int) -> int:
    """Punctuation glued to the closing mark belongs to the speech: ``“Yes”, said he``."""
    while end < limit and not text[end].isspace() and not text[end].isalnum():
        if text[end] in "([{“‘«\"'":
            break
        end += 1
    return end


def _kind_of(text: str, quotation: Quotation, *, after_speech: bool) -> SegmentKind:
    """Tell speech and thoughts from titles, mottoes, ships' names and scare quotes."""
    before, after = text[: quotation.start], text[quotation.end :]
    inner = text[quotation.start : quotation.end].strip("\"“”„‟'‘’«» \t\n")
    words = len(inner.split())
    tag = _tag_follows(after) or _tag_precedes(before)
    if tag is not None:
        return SegmentKind.THOUGHT if tag.lower() in THOUGHT_VERBS else SegmentKind.DIALOGUE
    if _is_speech_without_tag(before, inner, after, words, after_speech=after_speech):
        return SegmentKind.DIALOGUE
    return SegmentKind.NARRATION


def _is_speech_without_tag(
    before: str, inner: str, after: str, words: int, *, after_speech: bool
) -> bool:
    if not inner:
        return not before.strip() and not after.strip()
    pauses = inner[-1] in ",.!?…—–-;:" or after.lstrip()[:1] in tuple(".,!?;")
    sentence_goes_on = after.lstrip()[:1].islower()
    lead = before.rstrip()[-1:]
    if lead in ("", *'.!?…:;—–-)"”’»'):  # the quotation starts a sentence of its own
        return pauses or not sentence_goes_on or words > _SCARE_QUOTE_WORDS
    if lead == ",":
        resumes = after_speech and inner[0].islower()
        complete = inner[0].isupper() and inner[-1] in ".!?…"
        return resumes or complete or words > _SCARE_QUOTE_WORDS
    if _NAMING.search(before):
        return words > 2 * _SCARE_QUOTE_WORDS
    return words > _SCARE_QUOTE_WORDS and pauses


def _tag_follows(after: str) -> str | None:
    """The speech verb in the clause right after a quotation: ``” said the old man,``."""
    clause = after.lstrip(" \n\t,.-—–")
    if end := _CLAUSE_END.search(clause):
        clause = clause[: end.start()]
    found = SPEECH_VERB.search(clause)
    if found is None or len(clause[: found.start()].split()) > 7:
        return None
    return found.group()


def _tag_precedes(before: str) -> str | None:
    """The speech verb that announces a quotation: ``and said in a low voice, “``."""
    stripped = before.rstrip()
    sentence = _SENTENCE_END.split(re.sub(r"\b(Mrs?|Dr|St|Ms)\.", r"\1", stripped))[-1]
    found = list(SPEECH_VERB.finditer(sentence))
    if not found:
        return None
    verb = found[-1]
    distance = len(sentence[verb.end() :].split())
    announced = stripped[-1:] in (",", ":", "—", "–", "-")
    if verb.group().lower() == "called" and not announced:
        return None  # usually called “The Stars and Stripes”
    return verb.group() if distance <= (16 if announced else 2) else None


def _split_dashed(text: str) -> list[_Cut]:
    """Split a paragraph that a dash marks as speech: ``—No sé —dijo él—. Quizá.``"""
    lead = re.match(r"\s*(?:[—–―]|--)\s*", text)
    inner_dashes = [m.start() for m in _INNER_DASH.finditer(text, lead.end() if lead else 0)]
    cuts: list[_Cut] = []
    position = 0
    in_tag = False
    for border in [*inner_dashes, len(text)]:
        if border < position:
            continue
        if in_tag:  # this dash gives the word back, and closes the tag it belongs to
            end = _take_punctuation(text, border, len(text))
            cuts.append(_Cut(position, end, SegmentKind.NARRATION))
            position, in_tag = end, False
        else:
            cuts += _split_unquoted_tag(text, position, border)
            position = border
            in_tag = _TAG_AFTER_DASH.match(text, border) is not None
    cuts.append(_Cut(position, len(text), SegmentKind.DIALOGUE))
    return _joined(cuts)


def _split_unquoted_tag(text: str, start: int, end: int) -> list[_Cut]:
    cuts: list[_Cut] = []
    position = start
    for match in _UNQUOTED_TAG.finditer(text, start, end):
        cuts.append(_Cut(position, match.start("tag"), SegmentKind.DIALOGUE))
        cuts.append(_Cut(match.start("tag"), match.end("tag"), SegmentKind.NARRATION))
        position = match.end("tag")
    cuts.append(_Cut(position, end, SegmentKind.DIALOGUE))
    return cuts


def _joined(cuts: Iterable[_Cut]) -> list[_Cut]:
    """Join neighbours of the same kind."""
    result: list[_Cut] = []
    for cut in cuts:
        if result and result[-1].kind is cut.kind:
            result[-1] = replace(result[-1], end=cut.end)
        else:
            result.append(cut)
    return result


def _placed(cuts: Iterable[_Cut], text: str, paragraph: Paragraph) -> list[Piece]:
    """Trim whitespace, give stray punctuation to a neighbour, and shift to chapter offsets."""
    kept: list[_Cut] = []
    pending: int | None = None  # start of punctuation still looking for a home
    for cut in cuts:
        inner = text[cut.start : cut.end]
        if not inner.strip():
            continue
        start = cut.start + len(inner) - len(inner.lstrip())
        end = cut.start + len(inner.rstrip())
        if not any(char.isalnum() for char in inner):
            if kept:
                kept[-1] = replace(kept[-1], end=end)
            else:
                pending = start if pending is None else pending
            continue
        kept.append(replace(cut, start=start if pending is None else pending, end=end))
        pending = None
    if pending is not None:  # a paragraph without a single word
        kept.append(_Cut(pending, len(text.rstrip()), SegmentKind.NARRATION))
    return [
        Piece(
            paragraph.index,
            paragraph.start + cut.start,
            paragraph.start + cut.end,
            cut.kind,
            cut.continues,
        )
        for cut in kept
    ]
