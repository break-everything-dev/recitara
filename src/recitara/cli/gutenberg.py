"""``recitara gutenberg``: find and fetch public-domain books."""

from typing import Annotated

import typer
from rich.table import Table

from recitara.cli.options import JsonOption
from recitara.cli.session import session
from recitara.cli.steps import show_new_project

app = typer.Typer(no_args_is_help=True, help="Find and fetch books from Project Gutenberg.")


@app.command()
def search(
    ctx: typer.Context,
    words: Annotated[list[str], typer.Argument(help="Title, author, or both.")],
    as_json: JsonOption = False,
) -> None:
    """Search the catalogue."""
    run = session(ctx)
    found = run.studio.intake.search_gutenberg(" ".join(words))
    if as_json:
        run.print_json(found)
        return
    if not found:
        run.out.print("Nothing found.")
        return
    table = Table("Number", "Title", "Author", "Language", box=None, pad_edge=False)
    for entry in found:
        table.add_row(str(entry.id), entry.title, entry.author, entry.language)
    run.out.print(table)
    run.note("Next: recitara gutenberg get NUMBER, or recitara make gutenberg:NUMBER")


@app.command()
def get(
    ctx: typer.Context,
    number: Annotated[int, typer.Argument(min=1, help="The book's number in the catalogue.")],
    as_json: JsonOption = False,
) -> None:
    """Fetch a book and create a project from it."""
    run = session(ctx)
    show_new_project(run, run.studio.intake.from_gutenberg(number).id, as_json=as_json)
