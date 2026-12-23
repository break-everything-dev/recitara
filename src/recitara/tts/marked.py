"""A text in which some words come with their sounds, and what is done to it on the way.

A line is respelt, divided and given an ending before an engine sees it. The words whose sounds
are known are kept apart until the last moment, when each engine writes them in its own way.
"""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from recitara.ports import SaidAs
from recitara.tts.text import split_text, with_ending


@dataclass(frozen=True, slots=True)
class MarkedText:
    """A text and the words in it whose sounds are known, in order and apart."""

    text: str
    sounds: tuple[SaidAs, ...] = ()

    def between(self, change: Callable[[str], str]) -> "MarkedText":
        """Change everything but the marked words."""
        if not self.sounds:
            return MarkedText(change(self.text))
        text, sounds, at = "", [], 0
        for said in self.sounds:
            text += change(self.text[at : said.start])
            word = self.text[said.start : said.end]
            sounds.append(replace(said, start=len(text), end=len(text) + len(word)))
            text, at = text + word, said.end
        return MarkedText(text + change(self.text[at:]), tuple(sounds))

    def split(self, max_chars: int) -> list["MarkedText"]:
        """Divide what is too long for one request, and close every piece with a stop."""
        texts = split_text(self.text, max_chars)
        pieces, at = [], 0
        for number, text in enumerate(texts, start=1):
            start = self.text.index(text, at)
            at = start + len(text)
            inside = self.part(start, at)
            ended = with_ending(text, is_last=number == len(texts))
            pieces.append(MarkedText(ended, inside.sounds))
        return pieces

    def part(self, start: int, end: int) -> "MarkedText":
        """Return a stretch of the text with its marks. A word cut in two loses its mark."""
        return MarkedText(self.text[start:end], sounds_between(self.sounds, start, end))

    def written(self, say: Callable[[SaidAs], str]) -> str:
        """Put what ``say`` returns in place of every marked word; nothing leaves it as it is."""
        text, at = "", 0
        for said in self.sounds:
            word = self.text[said.start : said.end]
            text += self.text[at : said.start] + (say(said) or word)
            at = said.end
        return text + self.text[at:]


def sounds_between(sounds: Sequence[SaidAs], start: int, end: int) -> tuple[SaidAs, ...]:
    """Return the marks between two places of a text, counted from the first."""
    return tuple(
        replace(said, start=said.start - start, end=said.end - start)
        for said in sounds
        if start <= said.start and said.end <= end
    )


def respelt(said: SaidAs, word: str) -> str:
    """Return the respelling as the word was written: with a capital, or all in capitals."""
    if not said.respelling:
        return ""
    if len(word) > 1 and word.isupper():
        return said.respelling.upper()
    return said.respelling[:1].upper() + said.respelling[1:] if word[:1].isupper() else said.respelling


_OPEN, _CLOSE = "\ue000", "\ue001"
_PRIVATE = re.compile(f"{_OPEN}([^{_CLOSE}]*){_CLOSE}")


def fenced(sounds: str) -> str:
    """Wrap phonemes so that an engine's own module finds them again in the text."""
    return f"{_OPEN}{sounds}{_CLOSE}"


def has_fences(text: str) -> bool:
    """Whether there are phonemes in the text."""
    return _OPEN in text


def without_fences(text: str, instead: Callable[[str], str]) -> str:
    """Put what ``instead`` returns in place of all fenced phonemes."""
    return _PRIVATE.sub(lambda match: instead(match[1]), text)
