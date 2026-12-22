"""How written text is said aloud."""

import re
import unicodedata

from pydantic import Field

from recitara.domain.base import Model
from recitara.speechtext.languages import language_for
from recitara.speechtext.pronunciation import respell
from recitara.speechtext.rules import Expansion, rewrite
from recitara.speechtext.typography import punctuate, tidy

__all__ = ["Expansion", "Lexicon", "to_spoken", "to_words"]


class Lexicon(Model):
    """The user's pronunciations: written form to respelling, e.g. 'Otis' -> 'Oh-tis'."""

    entries: dict[str, str] = Field(default_factory=dict)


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
