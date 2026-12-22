"""How written text is said aloud."""

from pydantic import Field

from recitara.domain.base import Model


class Lexicon(Model):
    """The user's pronunciations: written form to respelling, e.g. 'Otis' -> 'Oh-tis'."""

    entries: dict[str, str] = Field(default_factory=dict)


def to_spoken(text: str, *, language: str = "en", lexicon: Lexicon | None = None) -> str:
    """Return what a careful reader would say for ``text``.

    Expands numbers, dates, money, abbreviations, Roman numerals and symbols, and drops
    characters that are not pronounced. Words that are already words are never touched,
    and sentence punctuation is kept because engines use it for intonation.
    """
    raise NotImplementedError


def to_words(text: str, *, language: str = "en") -> list[str]:
    """Return comparable words: spoken form, lower case, no punctuation, one spelling.

    Used on both sides when a transcript is compared with the page.
    """
    raise NotImplementedError
