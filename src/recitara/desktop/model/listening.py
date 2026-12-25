"""Words and numbers of the player."""

from collections.abc import Sequence
from typing import Any

from recitara.contract.projects import ChapterInfo
from recitara.contract.wording.format import clock, count, length
from recitara.desktop.model.report import lines_to_hear, was_checked
from recitara.domain.report import ChapterReport

RATES = (0.8, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0)
SKIP_S = 10.0
"""How far the two buttons beside the play button go."""
RUN_UP_S = 0.6
"""Start a moment early, so that a line does not begin in the middle of a breath."""


def rate_choices(rate: float) -> list[dict[str, Any]]:
    """Return the speeds to choose from, with the current one wherever it comes from."""
    return [{"value": r, "text": f"{r:g} ×"} for r in sorted({*RATES, rate})]


def beside_rate(rate: float, step: int) -> float:
    """Return the next speed up or down."""
    known = [r for r in RATES if (r > rate if step > 0 else r < rate)]
    if not known:
        return rate
    return min(known) if step > 0 else max(known)


def position_words(position: float, duration: float) -> str:
    """Return "0:19 of 9:50"."""
    return f"{clock(position)} of {clock(duration)}"


def chapter_note(chapter: ChapterInfo) -> str:
    """Return "10 min, 2 lines to hear, changed since"."""
    checks = chapter.checks
    doubtful = checks.warnings + checks.failed if checks else 0
    parts = [
        length(chapter.duration_s or 0),
        f"{count(doubtful, 'line')} to hear" if doubtful else "",
        "changed since" if chapter.stale else "",
    ]
    return ", ".join(part for part in parts if part)


def recorded_length(chapters: Sequence[ChapterInfo]) -> str:
    """Return "43 min recorded"."""
    return f"{length(sum(c.duration_s or 0 for c in chapters))} recorded"


def check_summary(report: ChapterReport) -> str:
    """Say what came of comparing a chapter with the book."""
    if not was_checked(report):
        later = " Once the listening model can be fetched, the page “Make” offers to do it."
        told = "This recording was not compared with the text."
        return told + later if report.waits_for_check else told
    lines = len(report.clips)
    listened = f"We listened to {'its only line' if lines == 1 else f'all {lines:,} lines'}."
    doubtful = len(lines_to_hear(report))
    if doubtful:
        return f"{listened} {count(doubtful, 'line needs', 'lines need')} your ear."
    if any(clip.accepted for clip in report.clips):
        return f"{listened} You found the doubtful ones fine."
    return f"{listened} Every word is there."
