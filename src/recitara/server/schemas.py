"""Request bodies, and the few answers that are not domain models."""

from pydantic import Field

from recitara.domain.base import Model
from recitara.domain.book import BookMetadata
from recitara.domain.delivery import Delivery
from recitara.domain.settings import ProductionSettings
from recitara.project.config import Preferences


class Health(Model):
    """Whether the basics are in place."""

    version: str
    ffmpeg: bool = Field(description="Whether the ffmpeg program was found")
    ffmpeg_help: str = Field(default="", description="How to install it, if it was not")


class ConfigUpdate(Preferences):
    """New defaults. What is left out stays as it is."""

    keys: dict[str, str] = Field(
        default_factory=dict,
        description="By service. 'set' leaves a key alone, an empty text forgets it",
    )


class GutenbergRequest(Model):
    """Which Project Gutenberg book to fetch."""

    ebook_id: int = Field(ge=1)


class ProjectPatch(Model):
    """Changes to a project. Fields left out, at any depth, stay as they are."""

    metadata: BookMetadata | None = None
    settings: ProductionSettings | None = None


class ChapterPatch(Model):
    """Changes to a chapter's label or its place in the audiobook."""

    title: str | None = None
    excluded: bool | None = None


class AnalyseRequest(Model):
    """How to read the book. Empty fields mean the user's defaults."""

    provider: str = Field(default="", description="'none' reads by rules, without a model")
    model: str = ""
    chapters: list[int] | None = Field(default=None, description="Indexes; unset means all")


class MergeRequest(Model):
    """Two entries that are the same person."""

    keep: str
    absorb: str


class AuditionRequest(Model):
    """What to hear. Everything is optional."""

    text: str = Field(default="", description="Empty: one of the character's own lines")
    phase: int | None = Field(default=None, ge=0, description="Position in `phases`")
    delivery: Delivery | None = None


class SegmentPatch(Model):
    """Who says a line, and how."""

    speaker: str | None = None
    delivery: Delivery | None = None


class RenderRequest(Model):
    """What to record. Chapters that are up to date are skipped unless forced."""

    chapters: list[int] | None = Field(default=None, description="Indexes; unset means all")
    force: bool = Field(default=False, description="Record from scratch, ignoring the cache")


class Pronunciations(Model):
    """Written forms and how they are said, e.g. 'Otis' -> 'Oh-tis'."""

    entries: dict[str, str]
