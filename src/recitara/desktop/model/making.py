"""What making an audiobook will take, and what each chapter still needs."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import NamedTuple

from recitara.contract.jobs import JobKind
from recitara.contract.projects import ChapterInfo, OutputFile, ProjectDetail
from recitara.contract.services import EngineEntry
from recitara.contract.wording.format import (
    chapter_name,
    count,
    estimated_length,
    join,
    length,
    size,
)
from recitara.desktop.model.engines import automatic_engine
from recitara.domain.settings import AudioFormat, CastMode, ProductionSettings

_EVERYTHING = "Every chapter is recorded."


class Need(StrEnum):
    """The first thing that is missing on the way to finished files."""

    READING = "reading"
    RECORDING = "recording"
    MIXING = "mixing"
    """The voices are fine; chapters are only put together again."""
    FILES = "files"
    NOTHING = "nothing"


@dataclass(frozen=True)
class Plan:
    """What is there, and what pressing the button leads to."""

    need: Need
    included: tuple[ChapterInfo, ...]
    pending: tuple[ChapterInfo, ...]
    """Chapters that have to be recorded or put together again."""

    @property
    def recorded(self) -> int:
        """How many chapters can be heard, up to date or not."""
        return sum(chapter.has_audio for chapter in self.included)


def plan_of(project: ProjectDetail, chapters: Sequence[ChapterInfo]) -> Plan:
    """Work out what is still to do for a book."""
    included = tuple(c for c in chapters if not c.excluded)
    pending = tuple(c for c in included if not c.has_audio or c.stale)
    exported = project.stages.exported
    if any(not c.has_script for c in included):
        need = Need.READING
    elif pending:
        need = Need.MIXING if all(c.remix_only for c in pending) else Need.RECORDING
    elif not exported.done or exported.stale or exported.pending:
        need = Need.FILES
    else:
        need = Need.NOTHING
    return Plan(need, included, pending)


def button(plan: Plan) -> str:
    """Return what the one button says. Nothing is left to press once all is done."""
    if plan.need is Need.MIXING:
        return "Put it together again"
    if plan.need is Need.FILES:
        return "Write the files"
    if plan.need is Need.NOTHING:
        return ""
    return "Finish the audiobook" if plan.recorded else "Make the audiobook"


def summary(
    plan: Plan, settings: ProductionSettings, engines: Sequence[EngineEntry], language: str = ""
) -> str:
    """Say in one breath what will happen."""
    chapters = count(len(plan.pending), "chapter")
    match plan.need:
        case Need.NOTHING:
            return f"{_EVERYTHING} The files are ready."
        case Need.FILES:
            return f"{_EVERYTHING} Only the files are missing."
        case Need.MIXING:
            return (
                f"{chapters} will be put together again. Nothing is spoken anew, so it takes a "
                "moment only."
            )
    long = length(estimated_length(sum(c.words for c in plan.pending)))
    return f"{chapters}, about {long}, {choices_in_words(settings, engines, language)}."


def chosen_engine(
    settings: ProductionSettings, engines: Sequence[EngineEntry], language: str = ""
) -> EngineEntry | None:
    """Return the engine that will speak, as far as the window knows it yet."""
    if settings.engine == "auto":
        return automatic_engine(engines, language)
    return next((e for e in engines if e.info.id == settings.engine), None)


def choices_in_words(
    settings: ProductionSettings, engines: Sequence[EngineEntry], language: str = ""
) -> str:
    """Return "full cast, dramatic, with background sounds, spoken by Kokoro"."""
    engine = chosen_engine(settings, engines, language)
    parts = [
        "full cast" if settings.cast_mode is CastMode.FULL_CAST else "single reader",
        settings.reading_style.value,
        "with background sounds" if settings.soundscape.enabled else "without background sounds",
        f"spoken by {engine.info.name}" if engine else "",
    ]
    return ", ".join(part for part in parts if part)


def way(plan: Plan, formats: Sequence[AudioFormat], engine: EngineEntry | None = None) -> str:
    """Say which steps the button takes, so that nobody is surprised by the first or the last."""
    fetching = ""
    if engine and engine.status.fetched_when_needed:
        info = engine.info
        fetching = (
            f"The voices of {info.name} are downloaded before the recording, "
            f"{size(info.download_mb * 1_000_000)}. "
        )
    files = f"{join([f.value.upper() for f in formats])} files"
    match plan.need:
        case Need.READING:
            return (
                "First the book is read, to find out who speaks and how. Then it is recorded, "
                f"and written as {files}. {fetching}"
            ).strip()
        case Need.RECORDING:
            return f"{fetching}After that it is written as {files}."
        case Need.MIXING:
            return f"After that it is written as {files}."
    return ""


def doubts(plan: Plan) -> int:
    """Count the lines that may have the wrong voice, as long as it is not too late."""
    if not plan.pending:
        return 0
    return sum(chapter.lines_to_check for chapter in plan.included)


class ChapterState(NamedTuple):
    """One line in the list of chapters."""

    name: str
    symbol: str
    note: str
    done: bool


def chapter_state(chapter: ChapterInfo, *, live: bool) -> ChapterState:
    """Say what a chapter still needs, or how long it has become."""
    name = chapter_name(chapter.title, chapter.index)
    if live:
        return ChapterState(name, "", "recording now", False)
    if chapter.has_audio and not chapter.stale:
        long = length(chapter.duration_s) if chapter.duration_s else ""
        return ChapterState(name, "circle-check", long, True)
    if chapter.stale:
        note = "to put together again" if chapter.remix_only else "changed since"
        return ChapterState(name, "refresh-cw", note, False)
    return ChapterState(name, "circle-dashed", "", False)


class SingleStep(NamedTuple):
    """One of the steps the button takes, for those who want to take it alone."""

    kind: JobKind
    label: str
    status: str
    action: str
    """What the button of this step says; empty if the step cannot be taken yet."""


def single_steps(
    plan: Plan, project: ProjectDetail, files: Sequence[OutputFile]
) -> list[SingleStep]:
    """Return reading, recording and writing, each with where it stands."""
    unread = sum(not c.has_script for c in plan.included)
    total = len(plan.included)
    model = project.analysis.model if project.analysis else ""
    how = f"Read with {model}" if model else "Read by rules, without a language model"
    read = "Not read yet" if unread == total else f"{count(unread, 'chapter')} not read yet"
    stale = project.stages.exported.stale
    written = f"{describe_files(files)}{', but something changed since' if stale else ''}"
    record = {
        Need.MIXING: "Only put it together again",
        Need.FILES: "",
        Need.NOTHING: "",
        Need.READING: "",
    }.get(plan.need, "Only record")
    return [
        SingleStep(
            JobKind.ANALYSE,
            "Read the book",
            read if unread else how,
            "Go to the first reading" if unread else "",
        ),
        SingleStep(
            JobKind.RENDER,
            "Record it",
            f"{plan.recorded} of {count(total, 'chapter')} recorded",
            record,
        ),
        SingleStep(
            JobKind.EXPORT,
            "Write the files",
            written if files else "Not written yet",
            ("Write them again" if files else "Only write the files") if plan.recorded else "",
        ),
    ]


def describe_files(files: Sequence[OutputFile]) -> str:
    """Return "7 files, 40 MB"."""
    return f"{count(len(files), 'file')}, {size(sum(file.size for file in files))}"
