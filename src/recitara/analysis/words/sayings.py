"""What the book itself says about how a word sounds."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from recitara.analysis.passages import BookIndex, Passage
from recitara.domain.book import Span
from recitara.domain.evidence import Evidence
from recitara.pronunciation.dictionary import english
from recitara.pronunciation.respelling import read_respelling
from recitara.pronunciation.sounds import Phones
from recitara.pronunciation.suggesting import plain_letters, suggest

_TALK = re.compile(
    r"\b(?:pronounc\w+|pronunciation|rhym\w+ (?:with|to)|sounds? like|spel(?:t|led|ling)|"
    r"accent on|syllables?|is said|are said|say it)\b",
    re.IGNORECASE,
)
_BRACKETED = r"\s*[(\[](?P<said>[A-Za-z]+(?:-[A-Za-z]+)+)[)\]]"
_RHYMES = r"\b[^.!?]{0,40}?\brhym\w+ (?:with|to) [“\"‘']?(?P<other>[A-Za-z]+)"
_SENTENCE = re.compile(r"[^.!?]*[.!?]+[”’\"')\]]*|[^.!?]+$")
_LONGEST = 300


@dataclass(frozen=True, slots=True)
class Saying:
    """A passage about the sound of a word, and the sound itself if it is stated plainly."""

    evidence: Evidence
    phones: Phones = ()


def sayings(words: Iterable[str], index: BookIndex) -> Mapping[str, Saying]:
    """Return for each word what the book says about it, if it does."""
    wanted = {word: re.compile(rf"(?<!\w){re.escape(word)}(?!\w)", re.IGNORECASE) for word in words}
    found: dict[str, Saying] = {}
    for passage in index.readable():
        talks = _TALK.search(passage.text) is not None
        if not talks and "(" not in passage.text:
            continue
        for word, pattern in wanted.items():
            if (match := pattern.search(passage.text)) is None:
                continue
            phones = _stated(word, passage.text)
            if (talks and _near(passage.text, match)) or phones:
                known = found.get(word)
                if known is None or (phones and not known.phones):
                    found[word] = Saying(_evidence(passage, match), phones)
    return found


def _near(text: str, match: re.Match[str]) -> bool:
    return any(abs(talk.start() - match.start()) < _LONGEST for talk in _TALK.finditer(text))


def _stated(word: str, text: str) -> Phones:
    """Read 'Aveley (AVE-lee)' and 'it rhymes with chalk'."""
    escaped = rf"(?<!\w){re.escape(word)}(?!\w)"
    if match := re.search(escaped + _BRACKETED, text, re.IGNORECASE):
        return read_respelling(match["said"]) or ()
    if match := re.search(escaped + _RHYMES, text, re.IGNORECASE):
        return _rhyme(word, match["other"])
    return ()


def _rhyme(word: str, other: str) -> Phones:
    """Give ``word`` its own beginning and the end of the word it rhymes with."""
    known = english().readings(plain_letters(other))
    if not known:
        return ()
    own, model = suggest(word).phones, known[0]
    at = next((i for i, phone in enumerate(model) if phone.stress == 1), 0)
    begins = next((i for i, phone in enumerate(own) if phone.stress == 1), 0)
    return (*own[:begins], *model[at:])


def _evidence(passage: Passage, match: re.Match[str]) -> Evidence:
    sentences = [s for s in _SENTENCE.finditer(passage.text) if s.end() > match.start()]
    start, end = sentences[0].start(), sentences[0].end()
    if len(sentences) > 1 and not _TALK.search(passage.text[start:end]):
        end = sentences[1].end()
    end = min(end, start + _LONGEST)
    quote = passage.text[start:end]
    start += len(quote) - len(quote.lstrip())
    offset = passage.paragraph.start
    return Evidence(
        quote=passage.text[start:end].strip(),
        span=Span(chapter=passage.chapter.index, start=offset + start, end=offset + end),
        source=passage.paragraph.source,
    )
