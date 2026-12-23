"""What a page writes in letters on purpose: names of letters, and stammering.

Everything else that looks like letters is a word, and is never spelt out. These two are found in
every English text, whatever is known about its words, and the voices are told how they sound.
"""

from collections.abc import Iterator, Sequence
from dataclasses import replace

from recitara.ports import SaidAs
from recitara.pronunciation.lettering import Letters, letters_in, plain_letters_of
from recitara.pronunciation.respelling import read_syllable
from recitara.pronunciation.sounds import Phones, to_ipa
from recitara.speechtext import stammers


def told_on_purpose(text: str) -> tuple[SaidAs, ...]:
    """Return a mark for whatever a voice would not name, or not stammer, by itself."""
    marks = [mark for letters in letters_in(text) for mark in _named(text, letters)]
    for stammer in stammers(text):
        # Only the attempts are told. The word itself is left to the voice, or to whoever knows it.
        end = stammer.end - len(stammer.word) - 1
        marks.append(
            SaidAs(stammer.start, end, to_ipa(attempts(stammer.tries)), stammer.tries, True)
        )
    return tuple(sorted(marks, key=lambda mark: mark.start))


def fluent(text: str, sounds: Sequence[SaidAs]) -> tuple[str, tuple[SaidAs, ...]]:
    """Take the attempts of a stammer out of a line, for a voice that makes a mess of them."""
    marks = list(sounds)
    for stammer in reversed([*stammers(text)]):
        start, end = stammer.start, stammer.end - len(stammer.word)
        text = text[:start] + text[end:]
        marks = [
            replace(mark, start=mark.start - (end - start), end=mark.end - (end - start))
            if mark.start >= end
            else mark
            for mark in marks
            if mark.end <= start or mark.start >= end
        ]
    return text, tuple(marks)


def attempts(tries: str) -> Phones:
    """Return the sounds of 'wuh-wuh', short and without stress."""
    return tuple(phone for part in tries.split("-") for phone in read_syllable(part) or ())


def _named(text: str, letters: Letters) -> Iterator[SaidAs]:
    if letters.apart:
        # Voices name single letters well, but take 'a' for the article and stop at an accent.
        for at in range(letters.start, letters.end):
            letter = text[at]
            if letter in "aA" or (letter.isalpha() and not letter.isascii()):
                plain = plain_letters_of([letter]).upper()
                name = Letters(at, at + 1, plain.lower())
                yield SaidAs(at, at + 1, to_ipa(name.phones), "" if letter == "A" else plain, True)
        return
    written = text[letters.start : letters.end]
    if letters.ending or set(letters.names) & set("aeiou") or not written.isascii():
        yield SaidAs(
            letters.start, letters.end, to_ipa(letters.phones), _for_readers(written, letters), True
        )


def _for_readers(written: str, letters: Letters) -> str:
    """Respell for voices that take only text: they know "P's", but read 'Ps' as two letters."""
    if len(letters.names) > 1:
        return ""
    if letters.ending:
        return f"{letters.names.upper()}'s" if letters.ending == "s" else ""
    return "" if written.isascii() else letters.names
