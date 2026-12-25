"""``recitara check``: how the recording compares with the text, and what to do about it."""

from typing import Annotated

import typer

from recitara.cli import tables
from recitara.cli.following import announce, result_of
from recitara.cli.options import (
    BackgroundOption,
    ChaptersOption,
    JsonOption,
    ProjectArg,
    chapter_of,
)
from recitara.cli.session import Exit, Session, ShowGroup, chapter_numbers, session
from recitara.contract.errors import NotFoundError, NotReadyError
from recitara.contract.outcomes import RenderOutcome
from recitara.contract.wording.format import count
from recitara.domain.report import ChapterReport, ClipReport, Verdict

app = typer.Typer(
    cls=ShowGroup,
    no_args_is_help=True,
    help="Show how the recording compares with the text, and settle what is doubtful.",
)

LinesArg = Annotated[
    list[str], typer.Argument(metavar="LINE…", help="Ids, as shown by `recitara check`.")
]


@app.command()
def show(
    ctx: typer.Context,
    project: ProjectArg,
    chapters: ChaptersOption = None,
    as_json: JsonOption = False,
) -> None:
    """Show line by line where the recording differs. `recitara check BOOK` does the same."""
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
        _print(run, project, reports, titles)
    if any(chapter.failed for chapter in reports):
        raise typer.Exit(Exit.CHECKS_FAILED)


def _print(
    run: Session, project: str, reports: list[ChapterReport], titles: dict[int, str]
) -> None:
    for chapter in reports:
        tables.print_report(run.out, titles[chapter.chapter], chapter)
    if any(clip.needs_attention for chapter in reports for clip in chapter.clips):
        run.note(
            f"\nHear a line: recitara script hear {project} LINE\n"
            f"It is fine:  recitara check accept {project} LINE …\n"
            f"It is not:   recitara check retake {project} LINE …"
        )
    if not run.studio.store.open(project).manifest().settings.validation.enabled:
        run.note(
            "Checking is switched off for this book, so new recordings are not compared with "
            f"the text. Switch it on: recitara settings {project} validation.enabled on"
        )


@app.command()
def accept(
    ctx: typer.Context,
    project: ProjectArg,
    lines: LinesArg,
    undo: Annotated[bool, typer.Option("--undo", help="Take it back: it is not fine.")] = False,
) -> None:
    """Say that you have listened to lines and found them fine, whatever the check says."""
    run = session(ctx)
    meant: dict[str, ClipReport] = {}
    for line in lines:
        clips = _clips(run, project, line)
        meant |= {c.utterance_id: c for c in clips if (c.accepted if undo else c.needs_attention)}
    if not meant:
        run.out.print("Nobody had doubts about that." if not undo else "That was not accepted.")
        return
    for name in meant:
        run.studio.checks.accept(project, chapter_of(name), name, accepted=not undo)
    now = "doubtful again" if undo else "fine and will not be mentioned again"
    run.out.print(f"{count(len(meant), 'line')} {'is' if len(meant) == 1 else 'are'} {now}.")


@app.command()
def retake(
    ctx: typer.Context,
    project: ProjectArg,
    lines: LinesArg,
    background: BackgroundOption = False,
    as_json: JsonOption = False,
) -> None:
    """Record lines again, and nothing else in their chapters that is up to date."""
    run = session(ctx)
    # Asked first: nothing should change if one of them is not there.
    wanted = dict.fromkeys(c.segment_ids[0] for line in lines for c in _clips(run, project, line))
    for line in wanted:
        run.client.retake(project, chapter_of(line), line)
    job = run.client.render(project, chapters=sorted({chapter_of(line) for line in wanted}))
    if background:
        announce(run, job, as_json=as_json)
        return
    result_of(run, job, RenderOutcome)
    clips = [clip for line in wanted for clip in _clips(run, project, line)]
    if as_json:
        run.print_json(clips)
    else:
        run.out.print(tables.clips(clips))
    if any(clip.needs_attention for clip in clips):
        run.note(
            f"Hear a line: recitara script hear {project} LINE\n"
            "The same line may come out better if it is said differently: recitara script direct"
        )
    if any(clip.verdict is Verdict.FAIL and not clip.accepted for clip in clips):
        raise typer.Exit(Exit.CHECKS_FAILED)


def _clips(run: Session, project: str, line: str) -> list[ClipReport]:
    """Return the recordings of a line of the script, or the one that is named.

    A long line is recorded in several pieces. ``c0-p1-s0`` is the line, ``c0-p1-s0-u1`` its
    second piece.
    """
    report = run.studio.store.open(project).report(chapter_of(line))
    if report is None:
        raise NotReadyError(f"Chapter {chapter_of(line) + 1} has not been recorded yet.")
    exact = [clip for clip in report.clips if clip.utterance_id == line]
    found = exact or [clip for clip in report.clips if line in clip.segment_ids]
    if not found:
        raise NotFoundError(f"There is no recording of a line “{line}”.")
    return found
