"""Projects as the interfaces show them."""

from collections import Counter

from pydantic import AwareDatetime, Field

from recitara.domain.base import Model
from recitara.domain.book import BookMetadata
from recitara.domain.report import ChapterReport, Verdict
from recitara.domain.settings import AudioFormat, ProductionSettings


class IngestOptions(Model):
    """Choices about how files are read."""

    chapter_pattern: str = ""
    """Regular expression for chapter headings. Empty means: detect them."""
    read_footnotes: bool = False
    read_captions: bool = False
    title: str = ""
    author: str = ""


class StageState(Model):
    """How far one step of the production is."""

    done: bool = Field(default=False, description="Complete, though perhaps out of date")
    stale: bool = Field(default=False, description="Something changed since; do it again")
    pending: tuple[int, ...] = Field(
        default=(), description="Indexes of the chapters this step still has to (re)do"
    )
    remix_only: tuple[int, ...] = Field(
        default=(),
        description="Those of `pending` whose voices are fine: the chapter is only put together "
        "again, which takes seconds",
    )
    message: str = Field(default="", description="A sentence for the user, empty if all is well")


class Stages(Model):
    """Every step, in order."""

    ingested: StageState = StageState()
    analysed: StageState = StageState()
    cast: StageState = StageState()
    rendered: StageState = StageState()
    exported: StageState = StageState()


class AnalysisRecord(Model):
    """Which model read the book, and when."""

    model: str = Field(default="", description="Empty: read by rules, without a language model")
    finished_at: AwareDatetime


class ProjectSummary(Model):
    """One line in the list of projects."""

    id: str
    title: str
    author: str = ""
    words: int = 0
    chapters: int = 0
    left_out: int = Field(default=0, description="Chapters that the user does not want to hear")
    duration_s: float = Field(default=0.0, description="Of what is recorded so far")
    lines_to_check: int = Field(default=0, description="Lines with an uncertain speaker")
    stages: Stages = Stages()
    updated_at: AwareDatetime | None = None
    has_cover: bool = False
    problem: str = Field(default="", description="Set if the project cannot be read")


class ProjectDetail(Model):
    """Everything about a project that fits on one page."""

    id: str
    metadata: BookMetadata
    settings: ProductionSettings
    stages: Stages
    engine: str = Field(description="The engine in use; empty while 'auto' is undecided")
    words: int
    chapters: int
    created_at: AwareDatetime
    updated_at: AwareDatetime
    has_cover: bool
    source_files: tuple[str, ...]
    passed_over: tuple[str, ...] = Field(description="Files that came along but are not books")
    warnings: tuple[str, ...] = Field(description="Doubts about how the book was read")
    obstacle: str = Field(
        default="",
        description="Why nothing can be recorded with these settings, and what to do: the speech "
        "engine does not read the language of the book",
    )
    output_folder: str = Field(description="Where finished files are, for people to find them")
    analysis: AnalysisRecord | None = None


class NewProject(Model):
    """What came of files that were handed in."""

    project: ProjectDetail
    known: bool = Field(description="The book was there already, made from the same files")


class CheckCounts(Model):
    """How many lines of a chapter came through the checks."""

    passed: int = Field(default=0, description="Audible, and the words match the text")
    warnings: int = 0
    failed: int = 0
    accepted: int = Field(default=0, description="Doubtful, but somebody found them fine")
    skipped: int = Field(default=0, description="Words not compared, but nothing else wrong")

    @classmethod
    def of(cls, report: ChapterReport) -> "CheckCounts":
        """Count the lines of a chapter by outcome.

        A line that is merely audible has not passed: nobody has compared the words.
        """
        doubtful = {Verdict.WARN, Verdict.FAIL}
        counts = Counter(
            Verdict.SKIPPED
            if clip.verdict is Verdict.PASS and clip.transcript.verdict is Verdict.SKIPPED
            else clip.verdict
            for clip in report.clips
            if clip.needs_attention or clip.verdict in {Verdict.PASS, Verdict.SKIPPED}
        )
        return cls(
            passed=counts[Verdict.PASS],
            warnings=counts[Verdict.WARN],
            failed=counts[Verdict.FAIL],
            accepted=sum(clip.accepted and clip.verdict in doubtful for clip in report.clips),
            skipped=counts[Verdict.SKIPPED],
        )


class ChapterInfo(Model):
    """One line in the list of chapters."""

    index: int
    title: str
    words: int
    has_script: bool
    has_audio: bool
    stale: bool = Field(description="There is audio, but something changed since")
    remix_only: bool = Field(description="Stale, but the voices are fine; takes seconds")
    duration_s: float | None
    excluded: bool
    lines_to_check: int = Field(description="Lines with an uncertain speaker, unconfirmed")
    checks: CheckCounts | None = Field(default=None, description="Unset without audio")
    waits_for_check: bool = Field(
        default=False,
        description="Recorded without the listening model. Recording the book again checks it now",
    )


class TimelineEntry(Model):
    """When a segment is heard, so a player can follow along with the text."""

    segment_id: str
    start_s: float
    end_s: float


class LocalFile(Model):
    """A file on this computer. Clients open it themselves."""

    path: str
    changed_at: AwareDatetime = Field(description="Tells a new recording from the one before")


class OutputFile(Model):
    """A finished file."""

    name: str
    path: str
    size: int = Field(description="Bytes")
    format: AudioFormat
    chapter: int | None = None


class Pronunciations(Model):
    """Written forms and how they are said, e.g. 'Otis' -> 'Oh-tis'."""

    entries: dict[str, str]
