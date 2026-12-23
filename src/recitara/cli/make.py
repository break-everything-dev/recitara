"""``recitara make``: from a book to audio files in one go."""

import re
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer
from pydantic import JsonValue

from recitara.cli.cast import bring_in, print_merge
from recitara.cli.display import showing_progress
from recitara.cli.options import (
    ChaptersOption,
    FormatOption,
    JsonOption,
    LlmOption,
    OutOption,
    audio_formats,
)
from recitara.cli.session import (
    Exit,
    Session,
    chapter_numbers,
    existing_folder,
    model_choice,
    session,
)
from recitara.cli.steps import require_ffmpeg, show_files
from recitara.contract.projects import IngestOptions
from recitara.project.wording import duration_text

_GUTENBERG = re.compile(r"(?:gutenberg:|https?://(?:www\.)?gutenberg\.org/ebooks/)(\d+)/?")


class CastChoice(StrEnum):
    """Who reads."""

    FULL = "full"
    SINGLE = "single"


class StyleChoice(StrEnum):
    """How they read."""

    DRAMATIC = "dramatic"
    PLAIN = "plain"


def make(
    ctx: typer.Context,
    book: Annotated[
        list[str],
        typer.Argument(help="A book, chapter files, a folder, or gutenberg:NUMBER."),
    ],
    engine: Annotated[
        str | None, typer.Option(help="Speech engine; see `recitara engines`.")
    ] = None,
    cast: Annotated[
        CastChoice | None, typer.Option(help="A voice for everyone, or one reader.")
    ] = None,
    style: Annotated[StyleChoice | None, typer.Option(help="Acted, or read calmly.")] = None,
    sounds: Annotated[
        bool | None, typer.Option("--sounds/--no-sounds", help="Ambience and sound effects.")
    ] = None,
    formats: FormatOption = None,
    out: OutOption = None,
    llm: LlmOption = None,
    chapters: ChaptersOption = None,
    cast_from: Annotated[
        str | None, typer.Option(help="Voices of an earlier book: a .cast.zip or a project id.")
    ] = None,
    chapter_pattern: Annotated[
        str, typer.Option(help="Regular expression for chapter headings, if detection fails.")
    ] = "",
    as_json: JsonOption = False,
) -> None:
    """Turn a book into an audiobook.

    Run the same command again after an interruption, or with other options: what is
    already done and still fits is not done twice.
    """
    run = session(ctx)
    wanted = chapter_numbers(chapters)
    settings = _settings(engine, cast, style, sounds, formats)
    require_ffmpeg()
    folder = existing_folder(out)

    project = _project_for(run, book, IngestOptions(chapter_pattern=chapter_pattern))
    if settings:
        run.studio.details.update(project, settings=settings)
    run.studio.production.check_ready(project)
    if cast_from:
        report = bring_in(run, project, cast_from)
        if not as_json:
            print_merge(run, report)

    _analyse_if_needed(run, project, llm, wanted)
    with showing_progress(run.err) as progress:
        recorded = run.studio.production.render(project, chapters=wanted, progress=progress)
    run.warn(recorded.warnings)
    with showing_progress(run.err) as progress:
        exported = run.studio.publishing.export(
            project, chapters=wanted, out_dir=folder, progress=progress
        )

    checks = recorded.checks
    if as_json:
        run.print_json(
            {
                "project": project,
                "duration_s": recorded.duration_s,
                "checks": checks,
                "warnings": [*recorded.warnings, *exported.warnings],
                "files": list(exported.files),
            }
        )
    else:
        run.out.print(f"Project   {project}")
        run.out.print(f"Duration  {duration_text(recorded.duration_s)}")
        run.out.print(
            f"Checks    {checks.passed} passed, {checks.warnings} doubtful, "
            f"{checks.failed} failed, {checks.skipped} unchecked"
        )
        show_files(run, exported.files)
        if checks.failed:
            run.note(f"See which lines: recitara check {project}")
    if checks.failed:
        raise typer.Exit(Exit.CHECKS_FAILED)


def _settings(
    engine: str | None,
    cast: CastChoice | None,
    style: StyleChoice | None,
    sounds: bool | None,
    formats: str | None,
) -> dict[str, JsonValue]:
    """Collect only what was asked for, so that a second run keeps earlier choices."""
    chosen: dict[str, JsonValue] = {}
    if engine is not None:
        chosen["engine"] = engine
    if cast is not None:
        chosen["cast_mode"] = "full_cast" if cast is CastChoice.FULL else "single_reader"
    if style is not None:
        chosen["reading_style"] = style.value
    if sounds is not None:
        chosen["soundscape"] = {"enabled": sounds}
    if formats is not None:
        chosen["output"] = {"formats": [f.value for f in audio_formats(formats)]}
    return chosen


def _project_for(run: Session, book: list[str], options: IngestOptions) -> str:
    """Find the project of an earlier run, or create one."""
    number = _GUTENBERG.fullmatch(book[0]) if len(book) == 1 else None
    source = int(number[1]) if number else [Path(name) for name in book]
    known = run.studio.intake.find_same(source, options)
    if known is not None:
        run.note(f"Going on with the project {known.id}.")
        return known.id
    if isinstance(source, int):
        project = run.studio.intake.from_gutenberg(source, options)
    else:
        project = run.studio.intake.from_paths(source, options)
    run.warn(run.studio.details.get(project.id).warnings)
    return project.id


def _analyse_if_needed(
    run: Session, project: str, llm: str | None, wanted: list[int] | None
) -> None:
    detail = run.studio.details.get(project)
    provider, model = model_choice(llm)
    missing = set(detail.stages.analysed.pending)
    if wanted is not None:
        missing &= set(wanted)
    used = detail.analysis.model if detail.analysis else ""
    # Naming another model than last time is a request to read the book again.
    another = llm is not None and run.studio.reading.model_name(provider, model) != used
    if not missing and not another:
        return
    with showing_progress(run.err) as progress:
        outcome = run.studio.reading.analyse(
            project, provider=provider, model=model, chapters=wanted, progress=progress
        )
    run.note(outcome.summary)
    run.warn(outcome.warnings)
