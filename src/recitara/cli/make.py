"""``recitara make``: from a book to audio files in one go."""

import re
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer
from pydantic import JsonValue

from recitara.cli.cast import bring_in, print_merge
from recitara.cli.downloads import agree_on_downloads
from recitara.cli.following import announce, result_of
from recitara.cli.options import (
    BackgroundOption,
    CaptionsOption,
    ChaptersOption,
    DownloadOption,
    FootnotesOption,
    FormatOption,
    JsonOption,
    LlmOption,
    OutOption,
    SetOption,
    audio_formats,
    chosen_settings,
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
from recitara.contract.outcomes import MakeOutcome
from recitara.contract.projects import IngestOptions
from recitara.contract.requests import ProjectPatch
from recitara.contract.settings import as_change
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
        typer.Argument(help="A book, chapter files, a folder, gutenberg:NUMBER, or a project."),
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
    put: SetOption = None,
    out: OutOption = None,
    llm: LlmOption = None,
    chapters: ChaptersOption = None,
    cast_from: Annotated[
        str | None, typer.Option(help="Voices of an earlier book: a .cast.zip or a project id.")
    ] = None,
    chapter_pattern: Annotated[
        str, typer.Option(help="Regular expression for chapter headings, if detection fails.")
    ] = "",
    footnotes: FootnotesOption = False,
    captions: CaptionsOption = False,
    yes: DownloadOption = False,
    force: Annotated[
        bool, typer.Option("--force", help="Record from scratch, even what is up to date.")
    ] = False,
    background: BackgroundOption = False,
    as_json: JsonOption = False,
) -> None:
    """Turn a book into an audiobook.

    Run the same command again after an interruption, or with other options: what is
    already done and still fits is not done twice.
    """
    run = session(ctx)
    wanted = chapter_numbers(chapters)
    settings = chosen_settings(put) | _settings(engine, cast, style, sounds, formats)
    provider, model = model_choice(llm)
    require_ffmpeg()
    folder = existing_folder(out)

    options = IngestOptions(
        chapter_pattern=chapter_pattern, read_footnotes=footnotes, read_captions=captions
    )
    project = _project_for(run, book, options)
    if settings:
        patch = ProjectPatch.model_validate({"settings": as_change(settings)})
        run.client.update_project(project, patch)
    if cast_from:
        report = bring_in(run, project, cast_from)
        if not as_json:
            print_merge(run, report)
    coming = run.client.will_fetch(
        project, provider=provider, model=model, chapters=wanted, force=force
    )
    agree_on_downloads(run, coming, yes=yes)
    job = run.client.make(
        project, provider=provider, model=model, chapters=wanted, folder=folder, force=force
    )
    if background:
        announce(run, job, as_json=as_json)
        return
    made = result_of(run, job, MakeOutcome)
    if made.analysed:
        run.note(made.analysed.summary)
    run.warn(made.warnings)
    _sum_up(run, project, made, as_json=as_json)


def _sum_up(run: Session, project: str, made: MakeOutcome, *, as_json: bool) -> None:
    recorded, exported = made.rendered, made.exported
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
    """Collect only what was asked for, by name, so that a second run keeps earlier choices."""
    chosen: dict[str, JsonValue] = {}
    if engine is not None:
        chosen["engine"] = engine
    if cast is not None:
        chosen["cast_mode"] = "full_cast" if cast is CastChoice.FULL else "single_reader"
    if style is not None:
        chosen["reading_style"] = style.value
    if sounds is not None:
        chosen["soundscape.enabled"] = sounds
    if formats is not None:
        chosen["output.formats"] = [f.value for f in audio_formats(formats)]
    return chosen


def _project_for(run: Session, book: list[str], options: IngestOptions) -> str:
    """Find the project of an earlier run, or create one."""
    name = book[0] if len(book) == 1 else ""
    if name and not Path(name).exists() and name in {p.id for p in run.client.projects()}:
        run.note(f"Going on with the project {name}.")
        if options != IngestOptions():
            run.warn(
                [
                    "Chapters, footnotes and captions are decided when a book is added, so these "
                    "options change nothing here. Name the file to add it once more."
                ]
            )
        return name
    number = _GUTENBERG.fullmatch(book[0]) if len(book) == 1 else None
    if number:
        found = run.client.create_project_from_gutenberg(int(number[1]), options, reuse=True)
    else:
        found = run.client.create_project(book, options, reuse=True)
    if found.known:
        run.note(f"Going on with the project {found.project.id}.")
    else:
        run.warn(found.project.warnings)
    return found.project.id
