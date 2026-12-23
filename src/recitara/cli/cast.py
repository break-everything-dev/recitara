"""``recitara cast``: the character dictionary in the terminal."""

from pathlib import Path
from typing import Annotated

import typer

from recitara.cli import tables
from recitara.cli.options import JsonOption, ProjectArg, chapter_of
from recitara.cli.session import Session, session
from recitara.contract.casts import MergeAction, MergeReport, VoiceKind
from recitara.contract.requests import LineRef, NewCharacterRequest

app = typer.Typer(
    no_args_is_help=True, help="Show the cast, add to it, or carry it to another book."
)

_ACTIONS = {
    MergeAction.REUSED: "keeps the voice",
    MergeAction.NEW_VOICE: "gets a new voice",
    MergeAction.ADDED: "added",
    MergeAction.KEPT: "unchanged",
}


@app.command()
def show(
    ctx: typer.Context,
    project: ProjectArg,
    character: Annotated[str, typer.Option(help="Only this character id.")] = "",
    as_json: JsonOption = False,
) -> None:
    """Print the dictionary: what is documented, what is inferred, and where to check."""
    run = session(ctx)
    cast = run.studio.casts.get(project)
    if character:
        from recitara.project.casts import require_character

        cast = cast.model_copy(update={"characters": (require_character(cast, character),)})
    if as_json:
        run.print_json(cast)
    else:
        tables.print_cast(run.out, cast, run.studio.details.get(project).engine)


@app.command("add")
def add_character(
    ctx: typer.Context,
    project: ProjectArg,
    name: Annotated[str, typer.Argument(help="What the book calls them.")],
    voice: Annotated[VoiceKind, typer.Option(help="Whose voice it is.")],
    age: Annotated[int | None, typer.Option(min=1, max=120, help="In years, roughly.")] = None,
    line: Annotated[
        str, typer.Option(help="A line they say, by its id in `script show --ids`.")
    ] = "",
    as_json: JsonOption = False,
) -> None:
    """Add somebody whom the reading missed. A new reading keeps them."""
    spoken = LineRef(chapter=chapter_of(line), segment=line) if line else None
    run = session(ctx)
    added = run.client.add_character(
        project, NewCharacterRequest(name=name, voice=voice, age=age, line=spoken)
    ).value
    if as_json:
        run.print_json(added)
        return
    says = " and says this line" if line else ""
    run.out.print(f"{added.name} is in the cast now{says}. Next: recitara cast show {project}")


@app.command("export")
def export_cast(
    ctx: typer.Context,
    project: ProjectArg,
    file: Annotated[Path | None, typer.Argument(help="Default: PROJECT.cast.zip")] = None,
) -> None:
    """Write the cast to a file for the next book of a series."""
    run = session(ctx)
    target = run.studio.casts.export(project, file or Path(f"{project}.cast.zip"))
    run.out.print(str(target), soft_wrap=True)


@app.command("import")
def import_cast(
    ctx: typer.Context,
    project: ProjectArg,
    source: Annotated[str, typer.Argument(help="A .cast.zip, a cast.json or a project id.")],
    as_json: JsonOption = False,
) -> None:
    """Bring in the voices of another book, before or after the analysis."""
    run = session(ctx)
    report = bring_in(run, project, source)
    if as_json:
        run.print_json(report)
    else:
        print_merge(run, report)


def bring_in(run: Session, project: str, source: str) -> MergeReport:
    """Import from a file if there is one of that name, else from a project."""
    file = Path(source)
    if file.exists() or file.suffix:
        return run.client.import_cast(project, file)
    return run.client.import_cast_from(project, source)


def print_merge(run: Session, report: MergeReport) -> None:
    """Say for each character what happened."""
    for entry in report.entries:
        match = f" (was {entry.matched_with})" if entry.matched_with else ""
        note = f": {entry.note}" if entry.note else ""
        run.out.print(f"{entry.name}{match} {_ACTIONS[entry.action]}{note}")
