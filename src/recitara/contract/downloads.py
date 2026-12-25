"""What is fetched from the internet: what it is, how much, and from whom.

Both interfaces show this before anything is fetched. The words are made here, so that both say the
same.
"""

from pydantic import Field

from recitara.contract.wording.format import capitalise, join, size
from recitara.domain.base import Model

LISTENING = "listening"
SOUNDS = "sounds"
CATALOGUE = "catalogue"
VOICES = "voices"
"""Stands for the voices of the engine that new books start with."""
EVERYTHING = "all"


class Download(Model):
    """Something that is fetched once and then stays on this computer."""

    id: str = Field(
        description="What `recitara download` calls it: an engine, `listening`, `sounds` or "
        "`catalogue`"
    )
    name: str = Field(description="In the middle of a sentence: 'the voices of Kokoro'")
    about: str = Field(default="", description="What it is good for, as a sentence")
    size_mb: float = Field(
        ge=0, description="What is still missing, or all of it if it is here; 0 if nobody knows"
    )
    hosts: tuple[str, ...] = Field(description="Who it comes from")
    here: bool = Field(default=False, description="On this computer already")
    at_most: bool = Field(
        default=False, description="How much of it is needed is not known beforehand"
    )
    state: str = Field(default="", description="What a yes or no cannot say: '12 of 170 are here'")

    @property
    def amount(self) -> str:
        """The size and whom it comes from: '354 MB from huggingface.co and github.com'."""
        source = f"from {join(self.hosts)}"
        if not self.size_mb:
            return source
        return f"{'up to ' if self.at_most else ''}{megabytes(self.size_mb)} {source}"

    @property
    def line(self) -> str:
        """All that has to be known before agreeing, for a list."""
        return f"{capitalise(self.name)}, {self.amount}"


class Announcement(Model):
    """What a piece of work would fetch, and what it goes without."""

    downloads: tuple[Download, ...] = ()
    notes: tuple[str, ...] = Field(
        default=(), description="What will be missing because nothing may be fetched, as sentences"
    )

    @property
    def size_mb(self) -> float:
        """Everything together."""
        return sum(download.size_mb for download in self.downloads)


def megabytes(amount: float) -> str:
    """Return "354 MB" or "1.3 GB"."""
    return size(round(amount * 1_000_000))
