"""Small, complete values for tests of the window; name only what matters."""

import json
from datetime import UTC, datetime
from functools import cache
from pathlib import Path

from recitara.contract.jobs import Job, JobKind, JobState
from recitara.contract.projects import ChapterInfo, ProjectSummary, Stages, StageState
from recitara.contract.services import EngineEntry
from recitara.domain.book import Chapter
from recitara.domain.cast import Cast, Character, CharacterRole
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineStatus, EngineTier
from recitara.domain.evidence import Basis
from recitara.domain.report import (
    AudibilityCheck,
    ClipReport,
    TranscriptCheck,
    Verdict,
    WordIssue,
)
from recitara.domain.script import ChapterScript, Segment, SegmentKind

DATA = Path(__file__).parent / "data"
START = datetime(2026, 1, 1, 10, tzinfo=UTC)


@cache
def canterville() -> dict:
    """The Canterville Ghost, in excerpts: chapters, cast, scripts and two recordings."""
    return json.loads((DATA / "canterville.json").read_text("utf-8"))


@cache
def canterville_chapters() -> list[Chapter]:
    return [Chapter.model_validate(c) for c in canterville()["chapters"]]


@cache
def canterville_scripts() -> list[ChapterScript]:
    return [ChapterScript.model_validate(s) for s in canterville()["scripts"]]


@cache
def canterville_cast() -> Cast:
    return Cast.model_validate(canterville()["cast"])


@cache
def long_cast() -> Cast:
    """Forty-six people and a narrator."""
    return Cast.model_validate_json((DATA / "middlemarch-cast.json").read_text("utf-8"))


def crowd(people: int) -> Cast:
    """As many as in the longest novels, of as many kinds as in the long cast."""
    narrator, *some = long_cast().characters
    others = (some[n % len(some)] for n in range(people - 1))
    renamed = (
        one.model_copy(update={"id": f"p-{n}", "name": f"{one.name} {n}"})
        for n, one in enumerate(others)
    )
    return Cast(characters=(narrator, *renamed))


def segment(**changes) -> Segment:
    values = {
        "id": "c0-p1-s0",
        "start": 0,
        "end": 10,
        "paragraph": 1,
        "kind": SegmentKind.DIALOGUE,
        "speaker": "otis",
        "speaker_basis": Basis.INFERRED,
        "speaker_confidence": 0.9,
    }
    return Segment(**{**values, **changes})


def character(**changes) -> Character:
    values = {"id": "otis", "name": "Mr. Otis", "role": CharacterRole.MAIN, "line_count": 1}
    return Character(**{**values, **changes})


def job(**changes) -> Job:
    values = {
        "id": "job-1",
        "kind": JobKind.RENDER,
        "subject": "book",
        "state": JobState.RUNNING,
        "stage": "render",
        "total": 100,
        "created_at": START,
        "started_at": START,
    }
    return Job(**{**values, **changes})


def chapter(index: int, **changes) -> ChapterInfo:
    values = {
        "index": index,
        "title": f"Chapter {index + 1}",
        "words": 1000,
        "has_script": True,
        "has_audio": False,
        "stale": False,
        "remix_only": False,
        "duration_s": None,
        "excluded": False,
        "lines_to_check": 0,
    }
    return ChapterInfo(**{**values, **changes})


def stages(*, analysed: bool = False, pending: tuple[int, ...] = (0, 1, 2)) -> Stages:
    return Stages(
        ingested=StageState(done=True),
        analysed=StageState(done=analysed),
        cast=StageState(done=analysed),
        rendered=StageState(done=not pending, pending=pending),
    )


def book(*, analysed: bool = False, pending: tuple[int, ...] = (0, 1, 2), **changes):
    values = {
        "id": "book",
        "title": "A Book",
        "author": "Somebody",
        "words": 3000,
        "chapters": 3,
        "stages": stages(analysed=analysed, pending=pending),
    }
    return ProjectSummary(**{**values, **changes})


def engine(
    engine_id: str,
    *,
    tier=EngineTier.LOCAL,
    available=True,
    fix="",
    can_install=False,
    fetched_when_needed=False,
    **changes,
) -> EngineEntry:
    info = EngineInfo(
        id=engine_id,
        name=engine_id.title(),
        tier=tier,
        summary="",
        licence="MIT",
        capabilities=EngineCapabilities(),
        **changes,
    )
    reason = "" if available else "It is not there."
    status = EngineStatus(
        available=available,
        reason=reason,
        fix=fix,
        can_install=can_install,
        fetched_when_needed=fetched_when_needed,
    )
    return EngineEntry(info=info, status=status)


def clip(*issues: WordIssue, problems: tuple[str, ...] = (), **changes) -> ClipReport:
    values = {
        "utterance_id": "u1",
        "segment_ids": ("c0-p1-s0",),
        "speaker": "otis",
        "expected": "I guess so.",
        "audibility": AudibilityCheck(
            verdict=Verdict.WARN if problems else Verdict.PASS,
            problems=problems,
            loudness_db=-20,
            peak_db=-3,
            clipped_share=0,
            silent_share=0,
        ),
        "transcript": TranscriptCheck(
            verdict=Verdict.WARN if issues else Verdict.PASS, match=0.9, issues=issues
        ),
    }
    return ClipReport(**{**values, **changes})
