"""How the unusual words of a book are said, and how we know.

A list of labels, like the script: it says how a word sounds, never what is read.
"""

from enum import StrEnum

from pydantic import Field

from recitara.domain.base import Model
from recitara.domain.book import Span
from recitara.domain.evidence import Attributed

WORDS_SCHEMA_VERSION = 2
"""Raise it when words are found in another way. Older lists are then made again, by rule."""


class WordKind(StrEnum):
    """Why a word needs care."""

    NAME = "name"
    """Always written with a capital: people, places, peoples."""
    WORD = "word"
    """Anything else no dictionary knows: invented, foreign, old or dialect."""
    NOISE = "noise"
    """'Shh', 'Brrr': letters that stand for a sound and not for a word."""
    INITIALS = "initials"
    """Capitals: 'FBI' is read letter by letter, 'NATO' is not."""


class UnusualWord(Model):
    """One word that a voice might stumble over."""

    written: str = Field(description="As the book writes it, without a possessive ending")
    kind: WordKind = WordKind.WORD
    said: Attributed[str] = Field(
        description="In the International Phonetic Alphabet, for all accents of English: "
        "'hərˈmaɪəni'. Empty if it is read letter by letter"
    )
    respelling: str = Field(
        default="", description="For people, or in the user's own words: 'her-MY-uh-nee'"
    )
    origin: str = Field(default="", description="The language or the world it comes from")
    count: int = Field(default=0, ge=0, description="How often the book has it")
    chapters: tuple[int, ...] = Field(default=(), description="Where it occurs")
    first: Span | None = Field(default=None, description="The first place in the book")


class ChosenReading(Model):
    """One place where a word with two readings stands, and which one is meant."""

    span: Span
    written: str
    said: Attributed[str] = Field(description="As in ``UnusualWord``")
    meaning: str = Field(default="", description="'a bow with arrows'")


class VoiceReadings(Model):
    """How one speech engine reads the words that are left to it."""

    engine: str
    asked: tuple[str, ...] = ()
    said: dict[str, str] = Field(
        default_factory=dict, description="Phonetic script by word, for those it can tell"
    )


class WordList(Model):
    """``words.json``: everything in one book that needs care."""

    schema_version: int = WORDS_SCHEMA_VERSION
    words: tuple[UnusualWord, ...] = ()
    readings: tuple[ChosenReading, ...] = ()
    voice: VoiceReadings | None = None

    def get(self, written: str) -> UnusualWord | None:
        """Return the entry for a word as the book writes it."""
        return next((word for word in self.words if word.written == written), None)
