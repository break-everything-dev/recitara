"""The forms a language model fills in about words. Labels only: how they sound, not what is read."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, Field

from recitara.analysis.answers import Text, Whole, one_of


class Sureness(StrEnum):
    """How well a model knows a word."""

    SURE = "sure"
    LIKELY = "likely"
    GUESS = "guess"


class Choice(StrEnum):
    """One of two readings."""

    A = "a"
    B = "b"
    UNCLEAR = "unclear"


class WordNote(BaseModel):
    """How one word sounds."""

    number: Whole
    word: Text = ""
    ipa: Text = Field(default="", description="Sounds in IPA, empty if as_letters")
    respelling: Text = Field(default="", description="In plain letters, like her-MY-uh-nee")
    as_letters: bool = False
    book_says: bool = False
    origin: Text = ""
    reason: Text = ""
    sure: Annotated[Sureness, one_of(Sureness.GUESS)] = Sureness.GUESS


class WordNotes(BaseModel):
    """Answers for one list of words."""

    words: list[WordNote]


class PlaceNote(BaseModel):
    """Which reading is meant in one place."""

    number: Whole
    why: Text = ""
    choice: Annotated[Choice, one_of(Choice.UNCLEAR)] = Choice.UNCLEAR


class PlaceNotes(BaseModel):
    """Answers for one list of places."""

    places: list[PlaceNote]
