"""One command per step, for doing things one at a time or from a script."""

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated

import typer

from recitara.cli import tables
from recitara.cli.following import announce, result_of
from recitara.cli.options import (
    BackgroundOption,
    CaptionsOption,
    ChaptersOption,
    FootnotesOption,
    FormatOption,
    JsonOption,
    LlmOption,
    OutOption,
    ProjectArg,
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
from recitara.contract.errors import NotReadyError
from recitara.contract.outcomes import AnalyseOutcome, ExportOutcome, Outcome, RenderOutcome
from recitara.contract.projects import IngestOptions
from recitara.contract.requests import ProjectPatch
from recitara.contract.settings import as_change
from recitara.project import ffmpeg


def new(
    ctx: typer.Context,
    files: Annotated[list[Path], typer.Argument(help="A book, chapter files, or a folder.")],
    title: Annotated[str, typer.Option(help="Overrides the title found in the file.")] = "",
    author: Annotated[str, typer.Option(help="Overrides the author found in the file.")] = "",
    chapter_pattern: Annotated[
        str, typer.Option(help="Regular expression for chapter headings, if detection fails.")
    ] = "",
    footnotes: FootnotesOption = False,
    captions: CaptionsOption = False,
    put: SetOption = None,
    as_json: JsonOption = False,
) -> None:
    """Create a project from a book."""
    run = session(ctx)
    options = IngestOptions(
        title=title,
        author=author,
        chapter_pattern=chapter_pattern,
        read_footnotes=footnotes,
        read_captions=captions,
    )
    settings = chosen_settings(put)
    details = run.studio.details
    details.require_engine(str(settings.get("engine", "auto")))  # Before there is a project.
    project = run.studio.intake.from_paths(files, options).id
    if settings:
        details.update(project, settings=as_change(settings))
    show_new_project(run, project, as_json=as_json)


def show_new_project(run: Session, project_id: str, *, as_json: bool) -> None:
    """Say what was made of a book: the moment to notice a wrong chapter split."""
    detail = run.studio.details.get(project_id)
    if as_json:
        run.print_json(detail)
        return
    run.out.print(tables.chapters(detail, run.studio.details.chapters(project_id)))
    left_out = len(run.studio.details.omissions(project_id))
    if left_out:
        run.note(
            f"{left_out} passages will not be read (licence, page numbers and the like); see: "
            f"recitara chapters unread {project_id}"
        )
    run.warn(detail.warnings)
    if detail.passed_over:
        run.warn([f"Not books, so not read: {', '.join(detail.passed_over)}"])
    if detail.obstacle:
        run.warn([detail.obstacle])
    run.out.print(f"Created {project_id}. Next: recitara analyse {project_id}")


def projects(ctx: typer.Context, as_json: JsonOption = False) -> None:
    """List all projects."""
    run = session(ctx)
    found = run.studio.details.all()
    if as_json:
        run.print_json(found)
    elif found:
        run.out.print(tables.projects(found))
    else:
        run.out.print("There are no projects yet. Start with: recitara make BOOK")


def analyse(
    ctx: typer.Context,
    project: ProjectArg,
    llm: LlmOption = None,
    chapters: ChaptersOption = None,
    background: BackgroundOption = False,
    as_json: JsonOption = False,
) -> None:
    """Find out who speaks, how, and what is heard."""
    run = session(ctx)
    provider, model = model_choice(llm)
    job = run.client.analyse(
        project, provider=provider, model=model, chapters=chapter_numbers(chapters)
    )
    if background:
        announce(run, job, as_json=as_json)
    else:
        report(run, result_of(run, job, AnalyseOutcome), as_json=as_json)


def render(
    ctx: typer.Context,
    project: ProjectArg,
    chapters: ChaptersOption = None,
    force: Annotated[
        bool, typer.Option("--force", help="Record from scratch, even what is up to date.")
    ] = False,
    put: SetOption = None,
    background: BackgroundOption = False,
    as_json: JsonOption = False,
) -> None:
    """Record every chapter that is missing or out of date."""
    run = session(ctx)
    _apply(run, project, put)
    job = run.client.render(project, chapters=chapter_numbers(chapters), force=force)
    if background:
        announce(run, job, as_json=as_json)
        return
    outcome = result_of(run, job, RenderOutcome)
    report(run, outcome, as_json=as_json)
    if outcome.checks.failed:
        run.note(f"See which: recitara check {project}")
        raise typer.Exit(Exit.CHECKS_FAILED)


def check(
    ctx: typer.Context,
    project: ProjectArg,
    chapters: ChaptersOption = None,
    as_json: JsonOption = False,
) -> None:
    """Show how the recording compares with the text, line by line where it differs."""
    run = session(ctx)
    wanted = chapter_numbers(chapters)
    folder = run.studio.store.open(project)
    titles = {
        c.index: c.title for c in folder.book().chapters if wanted is None or c.index in wanted
    }
    reports = [found for index in titles if (found := folder.report(index))]
    if not reports:
        raise NotReadyError(f"Nothing has been recorded yet. Next: recitara render {project}")
    if as_json:
        run.print_json(reports)
    else:
        for chapter in reports:
            tables.print_report(run.out, titles[chapter.chapter], chapter)
        if not folder.manifest().settings.validation.enabled:
            run.note(
                "Checking is switched off for this book, so new recordings are not compared with "
                f"the text. Switch it on: recitara settings {project} validation.enabled on"
            )
    if any(chapter.failed for chapter in reports):
        raise typer.Exit(Exit.CHECKS_FAILED)


def export(
    ctx: typer.Context,
    project: ProjectArg,
    formats: FormatOption = None,
    put: SetOption = None,
    chapters: ChaptersOption = None,
    out: OutOption = None,
    background: BackgroundOption = False,
    as_json: JsonOption = False,
) -> None:
    """Write the finished audio files."""
    run = session(ctx)
    require_ffmpeg()
    _apply(run, project, put)
    output = None
    if formats is not None:
        current = run.client.project(project).settings.output
        output = current.model_copy(update={"formats": audio_formats(formats)})
    job = run.client.export(
        project, output=output, chapters=chapter_numbers(chapters), folder=existing_folder(out)
    )
    if background:
        announce(run, job, as_json=as_json)
        return
    outcome = result_of(run, job, ExportOutcome)
    report(run, outcome, as_json=as_json)
    if not as_json:
        show_files(run, outcome.files)


def _apply(run: Session, project: str, put: Sequence[str] | None) -> None:
    """Change the settings that were given with ``--set``."""
    if settings := chosen_settings(put):
        patch = ProjectPatch.model_validate({"settings": as_change(settings)})
        run.client.update_project(project, patch)


def show_files(run: Session, names: Sequence[str]) -> None:
    """Name the folder once, then the files in it."""
    files = [Path(name) for name in names]
    for folder in dict.fromkeys(file.parent for file in files):
        run.out.print(f"In {folder}", soft_wrap=True)
        for file in files:
            if file.parent == folder:
                run.out.print(f"  {file.name}", soft_wrap=True)


def report(run: Session, outcome: Outcome, *, as_json: bool) -> None:
    """Print how a step went."""
    if as_json:
        run.print_json(outcome)
        return
    run.out.print(outcome.summary)
    run.warn(outcome.warnings)


def require_ffmpeg() -> None:
    """Stop before hours of work if the last step cannot succeed."""
    if advice := ffmpeg.missing():
        raise NotReadyError(advice)
