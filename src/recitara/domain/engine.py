"""What a speech engine can do, declared rather than discovered by failure."""

from enum import StrEnum

from pydantic import Field

from recitara.domain.base import Model


class EngineTier(StrEnum):
    """The three families of engine."""

    CLASSIC = "classic"
    """Rule-based or older synthesis. Runs on anything, sounds synthetic."""
    LOCAL = "local"
    """Neural models on the user's own machine."""
    REMOTE = "remote"
    """A paid or self-hosted API."""


class EngineCapabilities(Model):
    """What the renderer may ask of an engine. Whatever is missing is done by shaping."""

    voice_design: bool = Field(default=False, description="Accepts a description in words")
    voice_cloning: bool = Field(default=False, description="Accepts a reference recording")
    voice_blending: bool = Field(default=False, description="Can mix base voices")
    emotion: bool = False
    loudness: bool = Field(default=False, description="Can genuinely whisper or shout")
    pace: bool = False
    vocalisations: bool = False
    deterministic: bool = False
    speaks_in_context: bool = Field(
        default=False,
        description="Says short lines the way they sound inside their sentence, using the text "
        "before and after",
    )
    melody_sameness: float = Field(
        default=0.5,
        ge=0,
        le=1,
        description="How alike the tunes of its sentences are; 1 is always the same one. The "
        "renderer varies the melody accordingly",
    )
    phonemes: bool = Field(
        default=False,
        description="Can be told the sounds of a single word; others get it respelt",
    )
    languages: tuple[str, ...] = Field(
        default=("en",), description="Codes such as 'en'; empty if it depends on a server"
    )
    max_chars: int = Field(default=400, description="Longest text for one request")
    parallel_requests: int = Field(default=1, ge=1)

    def speaks(self, language: str) -> bool:
        """Whether a book in ``language``, e.g. ``de`` or ``de-AT``, can be read."""
        return not self.languages or language.split("-", maxsplit=1)[0].lower() in self.languages


class EngineInfo(Model):
    """Static description of an engine."""

    id: str
    name: str
    tier: EngineTier
    summary: str
    licence: str
    credit: str = Field(
        default="",
        description="What a finished audiobook has to say about its voices, word for word; empty "
        "if their terms ask for nothing",
    )
    private_use: bool = Field(
        default=False,
        description="The terms of its voices allow listening yourself but not passing audio on",
    )
    homepage: str = ""
    capabilities: EngineCapabilities
    needs_gpu: bool = False
    download_mb: int = 0
    hosts: tuple[str, ...] = Field(
        default=(),
        description="Whom it contacts: where its download comes from or, for a service, who gets "
        "the text. Empty if that depends on an address of the user's, or nobody is",
    )
    realtime_factor: float | None = Field(
        default=None,
        description="Computing time divided by playing time on two processor cores; "
        "empty if it was not measured",
    )
    tested: bool = Field(default=False, description="True only if we rendered and reviewed it")
    automatic: bool = Field(
        default=False,
        description="Whether 'auto' may choose it. Never true for one that costs money, needs a "
        "graphics card to be bearable, or has a single voice",
    )
    recommended_for: str = ""


class EngineStatus(Model):
    """Whether an engine can be used right now, and what to do if it cannot."""

    available: bool
    reason: str = ""
    fix: str = Field(default="", description="A command or an instruction for the user")
    can_install: bool = Field(default=False, description="Recitara can do that by itself")
    fetched_when_needed: bool = Field(
        default=False,
        description="Only files are missing, and the first recording downloads them",
    )
    still_to_fetch: str = Field(
        default="",
        description="What it will download when somebody is cast, although it can be used already",
    )
    still_to_fetch_mb: float = 0
    can_remove: bool = Field(
        default=False, description="Recitara installed it, and can free the space again"
    )

    @property
    def is_at_hand(self) -> bool:
        """Whether a recording can begin without the user doing anything first."""
        return self.available or self.fetched_when_needed
