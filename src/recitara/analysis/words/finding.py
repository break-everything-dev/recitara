"""Finds the words of a book that a voice might stumble over, without knowing how they are said."""

import re
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

from recitara.domain.book import Book, Chapter, ParagraphKind, Span
from recitara.domain.pronunciation import WordKind
from recitara.pronunciation.exclamations import noise
from recitara.pronunciation.initials import are_initials
from recitara.pronunciation.known import is_common, is_familiar_name, is_known
from recitara.pronunciation.lettering import letters_in
from recitara.speechtext import stammers, to_spoken

_WORD = re.compile(
    r"\b(?:[Mm]+-?[Hh]+[Mm]+|[Uu]+[Hh]+-[Hh]?[Uu]+[Hh]+)\b"
    r"|(?<![\w'’ʼ])(?<!\d[.,])[^\W\d_]+(?:['’ʼ][^\W\d_]+)*(?:(?<=in)['’](?!\w))?(?![\d_])"
)
_POSSESSIVE = re.compile(r"['’ʼ]s$", re.IGNORECASE)
_FOREIGN_LETTERS = re.compile(r"[\u0370-\u1dff\u1f00-\u1fff\u2e80-\uffff]")
_AROUND = 90
_MOSTLY = 0.8


@dataclass(slots=True)
class Found:
    """A word that needs care, and where it stands."""

    key: str
    forms: Counter[str] = field(default_factory=Counter)
    chapters: set[int] = field(default_factory=set)
    first: Span | None = None
    is_known: bool = False
    """The dictionary has it; it is here because it is a name that not every reader knows."""

    @property
    def count(self) -> int:
        """How often it occurs."""
        return self.forms.total()

    @property
    def written(self) -> str:
        """The commonest way to write it; headings in capitals count last."""
        return max(self.forms, key=lambda form: (not form.isupper(), self.forms[form]))

    @property
    def is_name(self) -> bool:
        """Whether it has a capital nearly every time."""
        capitals = sum(count for form, count in self.forms.items() if form[0].isupper())
        return capitals >= _MOSTLY * self.count

    @property
    def kind(self) -> WordKind:
        """What sort of word it is."""
        if noise(self.written) is not None:
            return WordKind.NOISE
        if self.written.isupper() and are_initials(self.written):
            return WordKind.INITIALS
        return WordKind.NAME if self.is_name else WordKind.WORD

    def add(self, other: "Found") -> None:
        """Count another form of the same word: 'Morlocks' with 'Morlock'."""
        self.forms[self.written] += other.count
        self.chapters |= other.chapters
        places = [span for span in (self.first, other.first) if span is not None]
        self.first = min(places, key=lambda span: (span.chapter, span.start))


def find(book: Book) -> list[Found]:
    """Return every word that needs care, the most frequent first."""
    words: dict[str, Found] = {}
    for chapter in book.chapters:
        for form, start, end in _words_of(chapter):
            key = form.lower().replace("’", "'").replace("ʼ", "'")
            entry = words.setdefault(key, Found(key))
            entry.forms[form] += 1
            entry.chapters.add(chapter.index)
            if entry.first is None:
                entry.first = Span(chapter=chapter.index, start=start, end=end)
    chosen = [entry for entry in words.values() if _needs_care(entry)]
    chosen = [entry for entry in chosen if _is_read_as_written(entry, book)]
    return sorted(_with_plurals(chosen), key=lambda entry: (-entry.count, entry.key))


def _words_of(chapter: Chapter) -> Iterator[tuple[str, int, int]]:
    no_words = _letters_of(chapter.text)
    for paragraph in chapter.paragraphs:
        if paragraph.kind is ParagraphKind.BREAK:
            continue
        for match in _WORD.finditer(chapter.text, paragraph.start, paragraph.end):
            form = _POSSESSIVE.sub("", match[0])
            if match.start() in no_words:
                continue
            if len(form) > 1 and not _FOREIGN_LETTERS.search(form):
                yield form, match.start(), match.start() + len(form)


def _letters_of(text: str) -> frozenset[int]:
    """Return where 'Ps and Qs' stand, and the attempts of somebody who stammers."""
    places = [one.start for one in letters_in(text) if one.ending]
    for stammer in stammers(text):
        places += range(stammer.start, stammer.end - len(stammer.word))
    return frozenset(places)


def _needs_care(entry: Found) -> bool:
    key = entry.key
    if is_common(key) or len(key) < 2:
        return False
    if noise(key) is not None:
        return True
    if not is_known(key):
        return True
    entry.is_known = True
    mostly_capitals = entry.is_name and not entry.written.isupper()
    return mostly_capitals and "'" not in key and not is_familiar_name(key)


def _is_read_as_written(entry: Found, book: Book) -> bool:
    """Whether the word reaches the voice: 'Mr' becomes 'Mister', 'XII' a number."""
    place = entry.first
    if place is None:
        return False
    text = next(c.text for c in book.chapters if c.index == place.chapter)
    around = text[max(0, place.start - _AROUND) : place.end + _AROUND]
    spoken = {match[0] for match in _WORD.finditer(to_spoken(around))}
    plain = {_POSSESSIVE.sub("", word).lower() for word in spoken}
    if entry.written.isupper() and are_initials(entry.written):
        return entry.written in {_POSSESSIVE.sub("", word) for word in spoken}
    return entry.key in plain


def _with_plurals(entries: Iterable[Found]) -> Iterator[Found]:
    by_key = {entry.key: entry for entry in entries}
    for key, entry in list(by_key.items()):
        for ending in ("es", "s"):
            single = by_key.get(key.removesuffix(ending)) if key.endswith(ending) else None
            if single is not None and single is not entry and len(single.key) > 2:
                single.add(entry)
                del by_key[key]
                break
    yield from by_key.values()
