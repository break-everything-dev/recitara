"""What clients send."""

from pydantic import Field

from recitara.contract.casts import VoiceKind
from recitara.contract.projects import IngestOptions
from recitara.domain.base import Model
from recitara.domain.book import BookMetadata
from recitara.domain.delivery import Delivery
from recitara.domain.script import Room
from recitara.domain.settings import OutputSettings, ProductionSettings

_PATH = "An absolute path on this computer"


class NewProjectRequest(Model):
    """Files or folders to make a project from. They are copied."""

    paths: tuple[str, ...] = Field(min_length=1, description=_PATH)
    options: IngestOptions = IngestOptions()
    reuse: bool = Field(
        default=False, description="Go on with the project that was made from the same files"
    )


class GutenbergRequest(Model):
    """Which Project Gutenberg book to fetch."""

    ebook_id: int = Field(ge=1)
    options: IngestOptions = IngestOptions()
    reuse: bool = Field(default=False, description="Go on with the project of this book")


class FileRequest(Model):
    """A file to read, or to write."""

    path: str = Field(min_length=1, description=_PATH)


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


class LineRef(Model):
    """One line of the script."""

    chapter: int = Field(ge=0, description="The chapter's `index`, counting from 0")
    segment: str = Field(min_length=1, description="The line's `id`")


class NewCharacterRequest(Model):
    """Somebody whom the reading missed."""

    name: str = Field(min_length=1, max_length=120)
    voice: VoiceKind
    age: int | None = Field(
        default=None, ge=1, le=120, description="In years; unset: worked out from the rest"
    )
    line: LineRef | None = Field(default=None, description="A line they say, given to them at once")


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


class ExportRequest(Model):
    """What to write. Without ``chapters`` the book has to be complete."""

    output: OutputSettings | None = Field(
        default=None, description="Becomes the project's setting; unset means as before"
    )
    chapters: list[int] | None = Field(default=None, description="Indexes; unset means all")
    folder: str = Field(default="", description=f"{_PATH}; empty: the project's output folder")


class MakeRequest(Model):
    """How to go the whole way. What is done already and still fits is not done again."""

    provider: str = Field(
        default="", description="Another one than last time has the book read again"
    )
    model: str = ""
    chapters: list[int] | None = Field(default=None, description="Indexes; unset means all")
    folder: str = Field(default="", description=f"{_PATH}; empty: the project's output folder")
    force: bool = Field(
        default=False, description="Record from scratch, also what is up to date and still fits"
    )


class TryRequest(Model):
    """A sentence to try an engine with."""

    text: str = Field(min_length=1, max_length=600)


class QuitRequest(Model):
    """Ends the service."""

    stop_work: bool = Field(default=False, description="Even if a job is running or waiting")
