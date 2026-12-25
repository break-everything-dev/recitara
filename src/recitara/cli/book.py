"""``recitara book``: what stands on the cover, and how far the audiobook is."""

from pathlib import Path
from typing import Annotated

import typer
from pydantic import JsonValue

from recitara.cli import tables
from recitara.cli.following import telling_what_follows
from recitara.cli.options import JsonOption, ProjectArg
from recitara.cli.session import ShowGroup, session
from recitara.contract.errors import NotFoundError

app = typer.Typer(
    cls=ShowGroup, no_args_is_help=True, help="Show the details of a book, or correct them."
)


@app.command()
def show(ctx: typer.Context, project: ProjectArg, as_json: JsonOption = False) -> None:
    """Show title, author, files and what is done. `recitara book BOOK` does the same."""
    run = session(ctx)
    book = run.studio.details.get(project)
    if as_json:
        run.print_json(book)
        return
    recorded = sum(c.duration_s or 0 for c in run.studio.details.chapters(project))
    cover = run.studio.store.open(project).cover
    run.out.print(tables.book(book, recorded, cover))
    run.warn([*book.warnings, *([book.obstacle] if book.obstacle else [])])


@app.command()
def edit(
    ctx: typer.Context,
    project: ProjectArg,
    title: Annotated[str | None, typer.Option(help="What the book is called.")] = None,
    author: Annotated[str | None, typer.Option(help="Who wrote it.")] = None,
    translator: Annotated[str | None, typer.Option(help="Who translated it.")] = None,
    year: Annotated[str | None, typer.Option(help="When it appeared.")] = None,
    series: Annotated[str | None, typer.Option(help="The series it belongs to.")] = None,
    number: Annotated[str | None, typer.Option(help="Which book of the series it is.")] = None,
    cover: Annotated[
        Path | None, typer.Option(help="A picture for the cover, JPEG or PNG. It is copied.")
    ] = None,
    as_json: JsonOption = False,
) -> None:
    """Correct what is written into the finished files. "" empties a field.

    The text that is read does not change, and nothing has to be recorded again.
    """
    said = {
        "title": title,
        "author": author,
        "translator": translator,
        "year": year,
        "series": series,
        "series_index": number,
    }
    changes: dict[str, JsonValue] = {k: v.strip() for k, v in said.items() if v is not None}
    if not changes and cover is None:
        raise typer.BadParameter("Say what to change, for example --author.")
    if changes.get("title") == "":
        raise typer.BadParameter("A book needs a title.", param_hint="--title")
    if cover is not None and not cover.is_file():
        raise NotFoundError(f"There is no file {cover}.")
    run = session(ctx)
    with telling_what_follows(run, project, quiet=as_json):
        if cover is not None:
            run.studio.details.set_cover(project, cover.read_bytes())
        book = run.studio.details.update(project, metadata=changes)
        if as_json:
            run.print_json(book)
        else:
            run.out.print("Kept.")
