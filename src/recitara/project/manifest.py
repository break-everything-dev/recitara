"""What ``project.json`` and the records next to the audio hold."""

from datetime import UTC, datetime
from typing import Any

from pydantic import AwareDatetime, Field, model_validator

from recitara.contract.projects import AnalysisRecord, Stages, TimelineEntry
from recitara.domain.base import Model
from recitara.domain.settings import ProductionSettings
from recitara.render import SoundCredit

SCHEMA_VERSION = 1


def now() -> datetime:
    """Return the current time, always with a time zone."""
    return datetime.now(UTC)


class ExportedFile(Model):
    """One file the user can take away."""

    name: str
    chapter: int | None = Field(default=None, description="Unset if it holds several chapters")


class ExportRecord(Model):
    """What the last export wrote."""

    fingerprint: str
    chapters: tuple[int, ...]
    files: tuple[ExportedFile, ...]
    finished_at: AwareDatetime
    whole: bool = Field(default=False, description="All chapters were wanted, and not some")


class RenderRecord(Model):
    """How a chapter's audio came about. Lives next to the audio as ``ch-NNN.json``."""

    fingerprint: str
    speech: str = Field(default="", description="The part of the fingerprint about the voices")
    engine: str
    duration_s: float
    finished_at: AwareDatetime
    timeline: tuple[TimelineEntry, ...] = ()
    credits: tuple[SoundCredit, ...] = ()


class Manifest(Model):
    """``project.json``: what cannot be derived from the other files.

    ``title`` to ``lines_to_check`` and ``stages`` are copies, kept here so that a list of
    projects can be shown without opening every book.
    """

    schema_version: int = SCHEMA_VERSION
    id: str
    title: str
    author: str = ""
    words: int = 0
    chapters: int = 0
    duration_s: float = 0.0
    lines_to_check: int = 0
    created_at: AwareDatetime = Field(default_factory=now)
    updated_at: AwareDatetime = Field(default_factory=now)
    origin: str = Field(default="", description="Digest that recognises the same book given twice")
    passed_over: tuple[str, ...] = Field(
        default=(), description="Files in the book's folder that are not books"
    )
    settings: ProductionSettings = ProductionSettings()
    engine_in_use: str = Field(
        default="",
        description="The engine 'auto' stands for. Pinned, so that installing another engine "
        "does not change the voices of a book half recorded",
    )
    excluded: tuple[int, ...] = Field(default=(), description="Chapters the user leaves out")
    pronunciations: dict[str, str] = Field(default_factory=dict)
    recasts: dict[str, int] = Field(
        default_factory=dict, description="Times a new voice was asked for, by character"
    )
    analysis: AnalysisRecord | None = None
    export: ExportRecord | None = None
    stages: Stages = Stages()

    @model_validator(mode="before")
    @classmethod
    def _bring_the_seed_within_its_limits(cls, raw: Any) -> Any:
        """Any number was taken once. A book that has one of those still has to open."""
        settings = raw.get("settings") if isinstance(raw, dict) else None
        if isinstance(settings, dict):
            seed = settings.get("seed")
            if isinstance(seed, int) and not 0 <= seed < 2**32:
                return {**raw, "settings": {**settings, "seed": seed % 2**32}}
        return raw

    @property
    def engine(self) -> str:
        """The speech engine this project uses, or ``""`` while that is undecided."""
        chosen = self.settings.engine
        return self.engine_in_use if chosen == "auto" else chosen
