"""Finds in a line the words whose sounds are known, and says how each form of them sounds."""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from functools import lru_cache

from recitara.ports import SaidAs
from recitara.pronunciation.on_purpose import told_on_purpose
from recitara.pronunciation.plain_spelling import plain_spelling
from recitara.pronunciation.sounds import Phone, Phones, parse, to_ipa
from recitara.speechtext import PlacedSound

_TOKEN = re.compile(r"[^\W\d_]+(?:['’ʼ-][^\W\d_]+)*(?:(?<=in)['’](?!\w))?")
_POSSESSIVE = re.compile(r"['’ʼ]s$", re.IGNORECASE)
_VOICELESS = ("p", "t", "k", "f", "θ", "x")
_HISSING = ("s", "z", "ʃ", "ʒ", "tʃ", "dʒ")


class Glossary:
    """The words of one production with their sounds, quick to look up."""

    def __init__(
        self,
        sounds: Mapping[str, str],
        places: Sequence[PlacedSound] = (),
        *,
        language: str = "en",
    ) -> None:
        self._places = places
        self._is_english = language.lower().startswith("en")
        self._by_form: dict[str, str] = {}
        for written, ipa in sounds.items():
            for form in (written[:1].upper() + written[1:], written.upper(), written):
                if form == written or form not in sounds:
                    self._by_form[form] = ipa

    def __bool__(self) -> bool:
        return bool(self._by_form or self._places)

    def in_text(self, text: str) -> tuple[SaidAs, ...]:
        """Return a mark for every known word of ``text``, endings included."""
        marks = []
        for match in _TOKEN.finditer(text):
            for start, end in _candidates(match):
                if ipa := self._look_up(text[start:end]):
                    marks.append(SaidAs(start, end, ipa, plain_spelling(ipa)))
        return tuple(marks)

    def on_purpose(self, text: str) -> tuple[SaidAs, ...]:
        """Return the known words, and what is spelt or stammered on purpose."""
        words = self.in_text(text)
        if not self._is_english:
            return words
        others = [
            mark
            for mark in told_on_purpose(text)
            if all(mark.end <= word.start or word.end <= mark.start for word in words)
        ]
        return tuple(sorted((*words, *others), key=lambda mark: mark.start))

    def in_line(self, spoken: str, written: str, chapter: int, start: int) -> tuple[SaidAs, ...]:
        """Do the same for a line of the book, and mark the words with two readings as well.

        ``written`` is what the page has from ``start`` on, ``spoken`` what became of it. A word
        with two readings is found by counting: the second 'read' of one is the second of the other.
        """
        marks = {said.start: said for said in self.on_purpose(spoken)}
        for place in self._places:
            at = place.start - start
            if place.chapter != chapter or not 0 <= at < len(written):
                continue
            pattern = re.compile(rf"(?<![\w'’]){re.escape(place.written)}(?![\w'’])", re.IGNORECASE)
            on_page = [match.start() for match in pattern.finditer(written)]
            said = [match.span() for match in pattern.finditer(spoken)]
            if at in on_page and len(on_page) == len(said):
                begin, end = said[on_page.index(at)]
                marks[begin] = SaidAs(begin, end, place.ipa)
        return tuple(marks[begin] for begin in sorted(marks))

    def _look_up(self, form: str) -> str:
        if ipa := self._by_form.get(form) or self._by_form.get(form.replace("’", "'")):
            return ipa
        stem = _POSSESSIVE.sub("", form)
        if stem == form and len(form) > 3 and form.endswith("s"):
            stem = form[:-1]
            if stem not in self._by_form and form.endswith("es"):
                stem = form[:-2]
        ipa = self._by_form.get(stem, "") if stem != form else ""
        return with_s(ipa) if ipa else ""


def sounds_between(sounds: Sequence[SaidAs], start: int, end: int) -> tuple[SaidAs, ...]:
    """Return the marks between two places of a text, counted from the first."""
    return tuple(
        replace(said, start=said.start - start, end=said.end - start)
        for said in sounds
        if start <= said.start and said.end <= end
    )


def _candidates(match: re.Match[str]) -> Iterable[tuple[int, int]]:
    """Return the whole word, or its parts if it is held together by hyphens."""
    if "-" not in match[0]:
        return [match.span()]
    parts = re.finditer(r"[^-]+", match[0])
    return [(match.start() + part.start(), match.start() + part.end()) for part in parts]


@lru_cache(maxsize=4096)
def with_s(ipa: str) -> str:
    """Return the possessive or the plural: 'Siobhan's', 'Morlocks', 'the Marches'."""
    phones: Phones = parse(ipa)
    last = phones[-1].symbol
    if last in _HISSING:
        return to_ipa((*phones, Phone("ɪ"), Phone("z")))
    return to_ipa((*phones, Phone("s" if last in _VOICELESS else "z")))
