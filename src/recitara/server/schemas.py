"""Request bodies, and the few answers that are not domain models."""

from pydantic import Field

from recitara.domain.base import Model
from recitara.domain.book import BookMetadata
from recitara.domain.delivery import Delivery
from recitara.domain.script import Room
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


class CueRequest(Model):
    """A sound at a place in the text."""

    at: int = Field(ge=0, description="Character offset where it is mentioned")
    until: int = Field(ge=0, description="End of the mention")
    sound: str = Field(min_length=1, max_length=200, description="Plain words: 'door creaking'")
    level: float | None = Field(default=None, ge=0, le=1, description="Unset: the usual level")


class CuePatch(Model):
    """Changes to a sound. A `level` of null goes back to the usual level."""

    sound: str | None = Field(default=None, min_length=1, max_length=200)
    level: float | None = Field(default=None, ge=0, le=1)


class BackgroundRequest(Model):
    """A sound that runs throughout a scene."""

    sound: str = Field(min_length=1, max_length=200, description="Plain words: 'forest wind'")
    level: float | None = Field(default=None, ge=0, le=1, description="Unset: the usual level")


class ScenePatch(Model):
    """Changes to a scene. `ambience` replaces the list; an empty one means silence."""

    setting: str | None = None
    mood: str | None = None
    room: Room | None = None
    ambience: list[BackgroundRequest] | None = None


class AcceptRequest(Model):
    """Somebody listened to a line."""

    utterance_id: str
    accepted: bool = True


class ImportFromRequest(Model):
    """The project whose cast is to be brought in."""

    project_id: str


class AnswerRequest(Model):
    """What the chat answered, as it is."""

    text: str = Field(min_length=1)


class RenderRequest(Model):
    """What to record. Chapters that are up to date are skipped unless forced."""

    chapters: list[int] | None = Field(default=None, description="Indexes; unset means all")
    force: bool = Field(default=False, description="Record from scratch, ignoring the cache")


class Pronunciations(Model):
    """Written forms and how they are said, e.g. 'Otis' -> 'Oh-tis'."""

    entries: dict[str, str]
