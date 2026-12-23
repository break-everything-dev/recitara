"""How written text is said aloud."""

import re
import unicodedata

from pydantic import Field

from recitara.domain.base import Model
from recitara.speechtext.english.stammering import Stammer, stammers
from recitara.speechtext.languages import language_for
from recitara.speechtext.pronunciation import respell
from recitara.speechtext.rules import Expansion, rewrite
from recitara.speechtext.typography import punctuate, tidy

__all__ = ["Expansion", "Lexicon", "PlacedSound", "Stammer", "stammers", "to_spoken", "to_words"]


class PlacedSound(Model):
    """How a word sounds in one place of the book, for words with two readings."""

    chapter: int
    start: int
    written: str
    ipa: str


class Lexicon(Model):
    """How words are said that the voices cannot be expected to know."""

    entries: dict[str, str] = Field(
        default_factory=dict,
        description="Written form to a respelling that takes its place: 'Otis' -> 'Ohtis'",
    )
    sounds: dict[str, str] = Field(
        default_factory=dict,
        description="Written form to phonetic script. The text stays; the voice is told the sound",
    )
    places: tuple[PlacedSound, ...] = ()


def to_spoken(
    text: str,
    *,
    language: str = "en",
    lexicon: Lexicon | None = None,
    heading: bool = False,
    log: list[Expansion] | None = None,
) -> str:
    """Return what a careful reader would say for ``text``.

    Expands numbers, dates, money, abbreviations, Roman numerals and symbols, and drops
    characters that are not pronounced. Words that are already words are never touched,
    and sentence punctuation is kept because engines use it for intonation.

    ``heading`` says that the text is a heading, where a lone 'I' is the number one and not
    the narrator. Every change made by a rule is appended to ``log``, if given.
    """
    rules = language_for(language)
    text = tidy(text)
    if lexicon is not None:
        text = respell(text, lexicon.entries)
    if heading:
        text = rewrite(text, rules.heading_rules, log)
    return punctuate(rewrite(text, rules.rules, log))


def to_words(text: str, *, language: str = "en") -> list[str]:
    """Return comparable words: spoken form, lower case, no punctuation, one spelling.

    Used on both sides when a transcript is compared with the page.
    """
    text = language_for(language).fluent(tidy(text))
    spoken = to_spoken(text, language=language).lower()
    spoken = spoken.replace("æ", "ae").replace("œ", "oe")
    plain = "".join(
        letter
        for letter in unicodedata.normalize("NFKD", spoken)
        if not unicodedata.combining(letter)
    )
    plain = re.sub(r"\bto-(?=day|night|morrow)", "to", plain)
    standard = language_for(language).comparable
    return [
        word
        for written in re.findall(r"[^\W_]+(?:['’][^\W_]+)*", plain)
        for word in standard(re.sub("['’]", "", written))
    ]
