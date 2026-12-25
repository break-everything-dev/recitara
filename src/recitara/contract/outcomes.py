"""What a long-running job has to say when it is done."""

from pydantic import Field

from recitara.contract.projects import CheckCounts
from recitara.domain.base import Model


class Outcome(Model):
    """A sentence for the user, and anything they should know although nothing failed."""

    summary: str
    warnings: tuple[str, ...] = ()


class AnalyseOutcome(Outcome):
    """What the analysis found."""

    characters: int = 0
    chapters: tuple[int, ...] = Field(default=(), description="Chapters with a new script")
    model: str = ""


class RenderOutcome(Outcome):
    """What was recorded."""

    recorded: tuple[int, ...] = ()
    remixed: tuple[int, ...] = Field(default=(), description="Only put together again")
    checked: tuple[int, ...] = Field(
        default=(), description="Recorded earlier without the listening model, and checked now"
    )
    unchanged: tuple[int, ...] = Field(default=(), description="Chapters that were up to date")
    duration_s: float = Field(default=0.0, description="Of all requested chapters together")
    checks: CheckCounts = CheckCounts()


class ExportOutcome(Outcome):
    """What was written."""

    duration_s: float = 0.0
    files: tuple[str, ...] = Field(default=(), description="Where the files are")


class MakeOutcome(Outcome):
    """What came of going the whole way. ``warnings`` holds those of every step."""

    analysed: AnalyseOutcome | None = Field(default=None, description="Unset if not needed")
    rendered: RenderOutcome
    exported: ExportOutcome


AnyOutcome = Outcome | AnalyseOutcome | RenderOutcome | ExportOutcome | MakeOutcome
"""Told apart by their fields: every kind has some that no other has."""
