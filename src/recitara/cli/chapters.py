"""``recitara chapters``: what is read, in how many parts, and what is left out."""

from typing import Annotated

import typer
from rich.text import Text

from recitara.cli import tables
from recitara.cli.following import telling_what_follows
from recitara.cli.options import JsonOption, ProjectArg
from recitara.cli.session import ShowGroup, chapter_numbers, session
from recitara.contract.wording.format import count
from recitara.contract.wording.omissions import REASONS, group_omissions
from recitara.domain.book import Omission, OmissionReason

app = typer.Typer(
    cls=ShowGroup,
    no_args_is_help=True,
    help="List the chapters, rename them, leave them out, and see what is not read.",
)

_FIRST = 5
_LONGEST = 160

Which = Annotated[str, typer.Argument(metavar="CHAPTERS", help="Which ones, e.g. 1-3,7.")]


@app.command()
def show(ctx: typer.Context, project: ProjectArg, as_json: JsonOption = False) -> None:
    """List the chapters and how far each one is. `recitara chapters BOOK` does the same."""
    run = session(ctx)
    listed = run.studio.details.chapters(project)
    if as_json:
        run.print_json(listed)
        return
    run.out.print(tables.chapter_list(listed))
    if left_out := len(run.studio.details.omissions(project)):
        run.note(
            f"\n{count(left_out, 'passage')} not read; see: recitara chapters unread {project}"
        )


@app.command()
def rename(
    ctx: typer.Context,
    project: ProjectArg,
    chapter: Annotated[int, typer.Argument(min=1, help="Which chapter, counted from 1.")],
    title: Annotated[str, typer.Argument(help="What it is to be called.")],
    as_json: JsonOption = False,
) -> None:
    """Give a chapter another name in the list of the player and in the names of files.

    The heading that is read aloud belongs to the text and stays as it is.
    """
    run = session(ctx)
    with telling_what_follows(run, project, quiet=as_json):
        changed = run.studio.details.update_chapter(project, chapter - 1, title=title)
        if as_json:
            run.print_json(changed)
        else:
            run.out.print(f"Chapter {chapter} is called “{changed.title}” now.")


@app.command("leave-out")
def leave_out(ctx: typer.Context, project: ProjectArg, chapters: Which) -> None:
    """Leave chapters out of the audiobook until you put them back. Nothing is deleted."""
    _include(ctx, project, chapters, wanted=False)


@app.command("put-back")
def put_back(ctx: typer.Context, project: ProjectArg, chapters: Which) -> None:
    """Take chapters that were left out into the audiobook again."""
    _include(ctx, project, chapters, wanted=True)


def _include(ctx: typer.Context, project: str, chapters: str, *, wanted: bool) -> None:
    indexes = chapter_numbers(chapters) or []
    run = session(ctx)
    now = "in the audiobook again" if wanted else "left out of the audiobook now"
    subject = f"Chapter {chapters} is" if len(indexes) == 1 else f"Chapters {chapters} are"
    with telling_what_follows(run, project, quiet=False):
        run.studio.details.include(project, indexes, wanted=wanted)
        run.out.print(f"{subject} {now}.")


@app.command()
def unread(
    ctx: typer.Context,
    project: ProjectArg,
    only: Annotated[
        OmissionReason | None, typer.Option("--reason", help="Only what is left out for this.")
    ] = None,
    everything: Annotated[
        bool, typer.Option("--all", help=f"Every passage in full, not the first {_FIRST}.")
    ] = False,
    as_json: JsonOption = False,
) -> None:
    """Show the passages of the book that will not be read, and why."""
    run = session(ctx)
    found = [o for o in run.studio.details.omissions(project) if only in {None, o.reason}]
    if as_json:
        run.print_json(found)
        return
    if not found:
        run.out.print("Nothing is left out.")
    for reason, passages in group_omissions(found):
        words = REASONS[reason]
        heading = Text(f"{words.title} ({reason.value})", style="bold")
        run.out.print(heading.append(f"  {count(len(passages), 'passage')}", "not bold dim"))
        run.out.print(f"  {words.why}")
        for passage in passages if everything else passages[:_FIRST]:
            run.out.print(_line(passage, whole=everything), soft_wrap=everything)
        if more := 0 if everything else len(passages[_FIRST:]):
            run.out.print(f"  … and {more:,} more: --all shows them.", style="dim")
        run.out.print()


def _line(passage: Omission, *, whole: bool) -> Text:
    text = " ".join(passage.text.split())
    if not whole and len(text) > _LONGEST:
        text = f"{text[:_LONGEST].rpartition(' ')[0]} …"
    where = f"{passage.source.file}:{passage.source.line}"
    return Text(f"  {where}  ", style="dim").append(text, "not dim")
