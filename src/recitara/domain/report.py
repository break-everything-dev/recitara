"""Results of checking the audio against the text."""

from enum import StrEnum

from pydantic import Field

from recitara.domain.base import Model


class Verdict(StrEnum):
    """Outcome of a check."""

    PASS = "pass"
    WARN = "warn"
    FAIL = "fail"
    SKIPPED = "skipped"


class WordIssueKind(StrEnum):
    """How the recording differs from the page."""

    MISSING = "missing"
    EXTRA = "extra"
    DIFFERENT = "different"


class WordIssue(Model):
    """One word-level difference between expected and recognised speech."""

    kind: WordIssueKind
    expected: str = ""
    heard: str = ""
    word_index: int = Field(ge=0, description="Index into the expected words")


class AudibilityCheck(Model):
    """Is there a clear voice, at a sensible level and speed?"""

    verdict: Verdict
    loudness_db: float
    peak_db: float
    clipped_share: float = Field(ge=0, le=1)
    silent_share: float = Field(ge=0, le=1)
    longest_silence_s: float = 0.0
    words_per_minute: float = 0.0
    problems: tuple[str, ...] = ()


class TranscriptCheck(Model):
    """Does what was said match what is written?"""

    verdict: Verdict
    match: float = Field(ge=0, le=1)
    heard: str = ""
    issues: tuple[WordIssue, ...] = ()


class Rewrite(Model):
    """A word of the page for which the voice was asked to say something else."""

    written: str
    spoken: str


class WordCheck(Model):
    """A name or an unusual word, checked by its sound and not by its spelling."""

    word: str
    meant: str = Field(description="In phonetic script: what the voice was asked for")
    respelling: str = Field(default="", description="The same for people: 'shih-VAWN'")
    heard: str = Field(default="", description="What the recogniser wrote in its place")
    verdict: Verdict


class ClipReport(Model):
    """Everything known about one synthesised utterance."""

    utterance_id: str
    segment_ids: tuple[str, ...]
    speaker: str
    expected: str
    accepted: bool = Field(default=False, description="Somebody listened and found it fine")
    start_s: float = Field(default=0.0, description="Position in the finished chapter")
    duration_s: float = 0.0
    attempts: int = 1
    take_id: str = Field(
        default="",
        description="Identifies this very recording: it changes when the line is recorded again",
    )
    audibility: AudibilityCheck
    transcript: TranscriptCheck
    words: tuple[WordCheck, ...] = Field(
        default=(), description="Words whose sound the voice was told"
    )
    rewrites: tuple[Rewrite, ...] = Field(
        default=(),
        description="Real words that were replaced, which no abbreviation or number explains",
    )

    @property
    def verdict(self) -> Verdict:
        """The worst of all checks."""
        order = (Verdict.SKIPPED, Verdict.PASS, Verdict.WARN, Verdict.FAIL)
        words = (word.verdict for word in self.words)
        return max(self.audibility.verdict, self.transcript.verdict, *words, key=order.index)

    @property
    def needs_attention(self) -> bool:
        """Whether somebody should listen to this line, and nobody has yet."""
        return self.verdict in {Verdict.WARN, Verdict.FAIL} and not self.accepted


class ChapterReport(Model):
    """Validation of one chapter."""

    chapter: int
    clips: tuple[ClipReport, ...]
    recogniser: str = ""
    waits_for_check: bool = Field(
        default=False,
        description="The words were to be compared with the page, but the listening model was not "
        "there. The next recording makes up for it",
    )
    duration_s: float = 0.0
    loudness_lufs: float | None = None
    peak_dbtp: float | None = None
    remarks: tuple[str, ...] = Field(
        default=(), description="Sentences for the user about the chapter as a whole"
    )

    @property
    def failed(self) -> tuple[ClipReport, ...]:
        """Clips that still fail after all retries and were not accepted by the user."""
        return tuple(c for c in self.clips if c.verdict is Verdict.FAIL and not c.accepted)
