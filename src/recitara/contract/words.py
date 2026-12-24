"""The list "Names and unusual words" as the clients see it."""

from pydantic import Field

from recitara.domain.base import Model
from recitara.domain.book import Span
from recitara.domain.evidence import Basis
from recitara.domain.pronunciation import WordKind


class WordInfo(Model):
    """One word, how it is said and how we know. The most doubtful and frequent come first."""

    written: str
    kind: WordKind
    said: str = Field(description="For people: 'her-MY-uh-nee', or what the user typed")
    ipa: str = Field(
        description="The same in phonetic script; empty if the letters are named, or if the user "
        "gave a spelling of their own"
    )
    basis: Basis = Field(description="'default' means that the voice reads it by itself")
    by_voice: bool = Field(
        default=False,
        description="The word is left to the voice, and this is how the voice reads it. If it is "
        "left to a voice that cannot tell, `said` is only what we expect",
    )
    sure: bool = Field(description="False: somebody should listen to it")
    reason: str = ""
    quote: str = Field(default="", description="What the book says about it")
    origin: str = Field(default="", description="The language, or 'invented', 'dialect'")
    count: int = Field(default=0, description="How often it occurs")
    first: Span | None = Field(default=None, description="The first place in the book")
    sentence: str = Field(default="", description="The sentence at that place")


class WordChange(Model):
    """How the user wants a word to be said."""

    word: str = Field(min_length=1, max_length=80)
    said: str = Field(
        default="",
        max_length=120,
        description="'shih-VAWN', '/ʃɪˈvɔːn/' or a spelling of one's own; empty: forget it",
    )


class HearWordRequest(Model):
    """A word to listen to, in the narrator's voice."""

    word: str = Field(min_length=1, max_length=80)
    said: str = Field(default="", max_length=120, description="Try this; unset: as it is now")
    in_sentence: bool = Field(default=True, description="False: the word alone")
