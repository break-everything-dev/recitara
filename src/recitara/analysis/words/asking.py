"""Asks a language model how words sound, once for the whole book.

The answers are labels, and they are doubted: phonetic signs that make no sense are refused, and
a word whose two spellings of the sound do not agree is marked for a person to hear. (Models are
known to write plain letters more reliably than phonetic signs, so the comparison means something.)
"""

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from recitara.analysis.passages import BookIndex, in_chunks, share_context
from recitara.analysis.questions import Questions, in_parts, load_prompt
from recitara.analysis.words.answers import (
    Choice,
    PlaceNote,
    PlaceNotes,
    Sureness,
    WordNote,
    WordNotes,
)
from recitara.analysis.words.finding import Found
from recitara.analysis.words.sayings import Saying
from recitara.domain.book import BookMetadata, Span
from recitara.domain.cast import Cast
from recitara.ports import UnusableAnswerError
from recitara.pronunciation.likeness import distance
from recitara.pronunciation.readings import Occurrence
from recitara.pronunciation.respelling import read_respelling
from recitara.pronunciation.sounds import Phones, UnreadableSoundsError, parse
from recitara.pronunciation.spelling import is_odd
from recitara.pronunciation.suggesting import suggest

MOST_WORDS = 240
"""Two questions with a large model. What is left is rare and read by rule."""
_WORDS_AT_ONCE = 120
_TOKENS_PER_WORD = 75
_MOST_PLACES = 400
_PLACES_AT_ONCE = 100
_TOKENS_PER_PLACE = 25
_CONTEXT = 110
_SENTENCE_END = re.compile(r"(?<=[.!?…])[”’\"')\]]*\s+|\n\s*\n")
_CONFIDENCE = {Sureness.SURE: 0.95, Sureness.LIKELY: 0.75, Sureness.GUESS: 0.5}
_DISAGREE = 1.2
"""Two spellings of one sound may differ by a blurred vowel, not by a consonant."""
_UNSURE = 0.45


@dataclass(frozen=True, slots=True)
class Told:
    """What the model said about a word, after it was checked."""

    phones: Phones
    """Empty: letter by letter."""
    confidence: float
    reason: str
    origin: str
    book_says: bool


def in_order_of_need(words: Sequence[Found]) -> list[Found]:
    """Sort words by how much is lost if they are said wrong."""

    def need(entry: Found) -> float:
        weight = 1.05 - suggest(entry.written).confidence
        if entry.is_name:
            weight *= 2
        if is_odd(entry.written):
            weight *= 3
        return -weight * entry.count

    return sorted(words, key=lambda entry: (need(entry), entry.key))


def ask_words(
    words: Sequence[Found],
    said: Mapping[str, Saying],
    metadata: BookMetadata,
    cast: Cast | None,
    index: BookIndex,
    questions: Questions,
) -> dict[str, Told]:
    """Return what the model knows, by key. Words without a usable answer are missing."""
    chosen = in_order_of_need(words)[:MOST_WORDS]
    people = _people(cast)
    lines = {entry.key: _line(entry, said.get(entry.key), people, index) for entry in chosen}
    budget = share_context(
        questions.context_tokens,
        load_prompt("words").system.template,
        most_text=12_000,
        most_answer=_WORDS_AT_ONCE * _TOKENS_PER_WORD,
    )
    at_once = max(10, budget.answer_tokens // _TOKENS_PER_WORD)

    def ask(some: list[Found]) -> dict[str, Told]:
        notes = questions.ask(
            "words",
            WordNotes,
            max_output_tokens=budget.answer_tokens + 500,
            title=metadata.title,
            author=f" by {metadata.author}" if metadata.author else "",
            words="\n".join(f"{n}. {lines[entry.key]}" for n, entry in enumerate(some, start=1)),
            count=str(len(some)),
        ).words
        return _matched(some, notes)

    answers: dict[str, Told] = {}
    for batch in in_chunks(chosen, lambda _: 1, at_once):
        for part in in_parts(batch, ask, _nothing):
            answers |= part
    return answers


def _nothing(_words: list[Found], _error: UnusableAnswerError) -> dict[str, Told]:
    return {}


def _line(entry: Found, saying: Saying | None, people: Mapping[str, str], index: BookIndex) -> str:
    parts = [f"{entry.written} ×{entry.count}"]
    who = people.get(entry.key)
    if who:
        parts.append(f"| {who}")
    if entry.first is not None:
        parts.append(f"| “{_around(entry.first, index)}”")
    if saying is not None:
        parts.append(f"| THE BOOK SAYS: “{_flat(saying.evidence.quote)}”")
    return " ".join(parts)


def _people(cast: Cast | None) -> dict[str, str]:
    """Who is behind a name, in a few words."""
    known: dict[str, str] = {}
    for character in cast.characters if cast else ():
        about = character.summary.split(". ")[0][:100] if character.summary else ""
        who = f"{character.name}, {about}" if about else character.name
        for name in (character.name, *character.aliases):
            for word in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)*", name):
                if word[0].isupper():
                    known.setdefault(re.sub("['’]s$", "", word).lower().replace("’", "'"), who)
    return known


def _around(place: Span, index: BookIndex) -> str:
    """Return the sentence, or as much of a long one as helps."""
    text = next(p.chapter.text for p in index.passages if p.chapter.index == place.chapter)
    start = max(0, place.start - _CONTEXT)
    before = _SENTENCE_END.split(text[start : place.start])
    after = _SENTENCE_END.split(text[place.end : place.end + _CONTEXT], maxsplit=1)
    lead = before[-1] if len(before) > 1 or not start else before[0].partition(" ")[2]
    is_whole = len(after) > 1 or place.end + _CONTEXT >= len(text)
    rest = after[0] if is_whole else after[0].rpartition(" ")[0]
    return _flat(lead + text[place.start : place.end] + rest)


def _excerpt(text: str, start: int, end: int, mark: str = "") -> str:
    before = text[max(0, start - _CONTEXT) : start]
    after = text[end : end + _CONTEXT]
    if start > _CONTEXT:
        before = before.partition(" ")[2]
    if end + _CONTEXT < len(text):
        after = after.rpartition(" ")[0]
    return f"{before}{mark}{text[start:end]}{mark}{after}"


def _flat(text: str) -> str:
    return " ".join(text.split())


def _matched(asked: Sequence[Found], notes: Sequence[WordNote]) -> dict[str, Told]:
    """Pair answers with words. The echoed word decides, because a number can slip."""
    by_word = {entry.written.lower(): entry for entry in asked}
    answers: dict[str, Told] = {}
    for note in notes:
        entry = by_word.get(note.word.lower())
        if entry is None and 1 <= note.number <= len(asked) and not note.word:
            entry = asked[note.number - 1]
        told = checked(note) if entry is not None else None
        if entry is not None and told is not None and _has_a_voice(told.phones):
            answers.setdefault(entry.key, told)
    return answers


def _has_a_voice(phones: Phones) -> bool:
    """Whether there is something to say. A hush is "ʃ", but no voice can hold that alone."""
    return not phones or any(phone.is_vowel for phone in phones)


def checked(note: WordNote) -> Told | None:
    """Return an answer that makes sense, or ``None``."""
    if note.as_letters:
        sure = _CONFIDENCE[note.sure]
        return Told((), sure, note.reason or "Read letter by letter.", note.origin, note.book_says)
    phones = _parsed(note.ipa)
    respelt = read_respelling(note.respelling) or ()
    if not phones and not respelt:
        return None
    confidence, reason = _CONFIDENCE[note.sure], note.reason
    if phones and respelt and distance(phones, respelt) >= _DISAGREE:
        confidence = min(confidence, _UNSURE)
        reason = f"{reason} (Two answers for it did not agree: also “{note.respelling}”.)".strip()
    return Told(phones or respelt, confidence, reason, note.origin, note.book_says)


def _parsed(ipa: str) -> Phones:
    try:
        return parse(ipa) if ipa else ()
    except UnreadableSoundsError:
        return ()


# --- Words with two readings --------------------------------------------------------------


def ask_places(
    places: Sequence[tuple[Span, Occurrence]],
    title: str,
    text_of: Callable[[int], str],
    questions: Questions,
) -> dict[Span, tuple[int, str]]:
    """Return for each place that the model could decide the number of the reading, and why."""
    decided: dict[Span, tuple[int, str]] = {}

    def ask(some: list[tuple[Span, Occurrence]]) -> list[PlaceNote]:
        return questions.ask(
            "readings",
            PlaceNotes,
            max_output_tokens=_TOKENS_PER_PLACE * len(some) + 300,
            title=title,
            places="\n".join(
                f"{n}. {_flat(_excerpt(text_of(span.chapter), span.start, span.end, '**'))}"
                f" | a: {o.readings[0].meaning}; b: {o.readings[1].meaning}"
                for n, (span, o) in enumerate(some, start=1)
            ),
            count=str(len(some)),
        ).places

    def ask_and_match(some: list[tuple[Span, Occurrence]]) -> None:
        for note in ask(some):
            if 1 <= note.number <= len(some) and note.choice is not Choice.UNCLEAR:
                decided[some[note.number - 1][0]] = (int(note.choice is Choice.B), note.why)

    for batch in in_chunks(list(places)[:_MOST_PLACES], lambda _: 1, _PLACES_AT_ONCE):
        in_parts(batch, ask_and_match, lambda _some, _error: None)
    return decided
