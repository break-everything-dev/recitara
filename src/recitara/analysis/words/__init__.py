"""How the names and unusual words of a book are said: found by rule, answered by whoever knows.

In this order: what the book says itself, a language model that is asked once, and rules. The
user's own entries and those of an earlier book in the series are put on top by ``project``.
"""

from collections.abc import Sequence
from pathlib import Path

from recitara.analysis.passages import BookIndex
from recitara.analysis.questions import Questions
from recitara.analysis.waiting import RepeatedProgress
from recitara.analysis.words.asking import Told, ask_places, ask_words
from recitara.analysis.words.finding import Found, find
from recitara.analysis.words.sayings import Saying, sayings
from recitara.domain.book import Book, ParagraphKind, Span
from recitara.domain.cast import Cast
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.pronunciation import ChosenReading, UnusualWord, WordKind, WordList
from recitara.ports import AnsweredByHand, LanguageModel, NullProgress, Progress
from recitara.pronunciation.dictionary import english
from recitara.pronunciation.exclamations import drawn_out
from recitara.pronunciation.readings import Occurrence, occurrences
from recitara.pronunciation.respelling import respelling
from recitara.pronunciation.sounds import Phones, to_ipa
from recitara.pronunciation.spelling import is_odd
from recitara.pronunciation.suggesting import plain_letters, suggest

STAGE = "words"


def list_words(
    book: Book,
    model: LanguageModel | None,
    *,
    cast: Cast | None = None,
    cache_dir: Path | None = None,
    progress: Progress | None = None,
) -> WordList:
    """Find the words of ``book`` that need care and work out how they are said.

    ``cast`` tells the model who the people are. Only English books have such a list so far.
    """
    if not book.metadata.language.lower().startswith("en"):
        return WordList()
    report = RepeatedProgress(progress or NullProgress())
    report.update(STAGE, 0, 3, "Looking for names and unusual words")
    index = BookIndex(book)
    found = find(book)
    said = sayings((entry.key for entry in found), index)
    places = _places(book)
    told: dict[str, Told] = {}
    chosen: dict[Span, tuple[int, str]] = {}
    if model is not None:
        if isinstance(model, AnsweredByHand):
            model.while_waiting = report.waits_for
        questions = Questions(model, cache_dir)
        report.update(STAGE, 1, 3, "Asking how they are said")
        # How a noise is best made was tried with the voices. A model has never heard them.
        words = [entry for entry in found if entry.kind is not WordKind.NOISE]
        told = ask_words(words, said, book.metadata, cast, index, questions)
        report.update(STAGE, 2, 3, "Asking which reading is meant")
        texts = {chapter.index: chapter.text for chapter in book.chapters}
        unclear = [(span, one) for span, one in places if one.is_open]
        chosen = ask_places(unclear, book.metadata.title, texts.__getitem__, questions)
    report.update(STAGE, 3, 3, "")
    return WordList(
        words=tuple(_entry(e, said.get(e.key), told.get(e.key)) for e in found),
        readings=tuple(_readings(places, chosen)),
    )


def _entry(found: Found, saying: Saying | None, told: Told | None) -> UnusualWord:
    said, origin = _said(found, saying, told)
    phones = said[0]
    return UnusualWord(
        written=found.written,
        kind=found.kind,
        said=said[1],
        respelling=respelling(phones) if phones else "",
        origin=origin,
        count=found.count,
        chapters=tuple(sorted(found.chapters)),
        first=found.first,
    )


def _said(
    found: Found, saying: Saying | None, told: Told | None
) -> tuple[tuple[Phones, Attributed[str]], str]:
    """Choose between what the book says, what the model says and what the rules make of it."""

    def by(
        basis: Basis, phones: Phones, confidence: float, reason: str
    ) -> tuple[Phones, Attributed[str]]:
        evidence = (saying.evidence,) if saying and basis is Basis.DOCUMENTED else ()
        return phones, Attributed(
            value=to_ipa(phones) if phones else "",
            basis=basis,
            confidence=confidence,
            reason=reason,
            evidence=evidence,
        )

    if saying is not None and saying.phones:
        return by(Basis.DOCUMENTED, saying.phones, 0.9, "The book says so."), ""
    if told is not None:
        basis = Basis.DOCUMENTED if told.book_says and saying else Basis.INFERRED
        return by(basis, told.phones, told.confidence, told.reason), told.origin
    own = suggest(found.written)
    if _is_left_alone(found, own.origin):
        reason = "Spelt regularly, so the voice reads it by itself, probably like this."
        return by(Basis.DEFAULT, own.phones, own.confidence, reason), ""
    return by(Basis.INFERRED, own.phones, own.confidence, own.reason), own.origin


def _is_left_alone(found: Found, origin: str) -> bool:
    """Whether the voices may read this word by themselves.

    As long as the spelling follows English patterns they are as good at it as our own rules; that
    was measured. What they get wrong are spellings that follow none, and a few well-known names.
    """
    if origin or found.kind in (WordKind.NOISE, WordKind.INITIALS):
        return False
    if is_odd(found.written) or drawn_out(found.written) is not None:
        return False
    return not english().is_corrected(plain_letters(found.written))


def _places(book: Book) -> list[tuple[Span, Occurrence]]:
    return [
        (Span(chapter=chapter.index, start=one.start, end=one.end), one)
        for chapter in book.chapters
        for one in occurrences(chapter.text)
        if chapter.paragraph_at(one.start).kind is not ParagraphKind.BREAK
    ]


def _readings(
    places: Sequence[tuple[Span, Occurrence]], chosen: dict[Span, tuple[int, str]]
) -> list[ChosenReading]:
    result = []
    for span, one in places:
        if span in chosen:
            number, why = chosen[span]
            reading, confidence, reason = one.readings[number], 0.85, why or "From the sentence."
        elif one.chosen is not None:
            reading, confidence, reason = one.chosen, 0.8, "From the words next to it."
        else:
            continue
        result.append(
            ChosenReading(
                span=span,
                written=one.word,
                said=Attributed(
                    value=reading.ipa,
                    basis=Basis.INFERRED,
                    confidence=confidence,
                    reason=reason,
                ),
                meaning=reading.meaning,
            )
        )
    return result
