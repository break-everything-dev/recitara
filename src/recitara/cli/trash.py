"""``recitara remove`` and ``recitara trash``: letting go of a book, for now or for good."""

import sys
from collections import Counter
from typing import Annotated

import typer
from rich.table import Table

from recitara.cli.options import JsonOption, ProjectArg, YesOption
from recitara.cli.session import Session, session
from recitara.contract.trash import Trash
from recitara.contract.wording.format import count, size

app = typer.Typer(help="See the books you removed, put one back, or delete them for good.")

BookArg = Annotated[
    str, typer.Argument(metavar="BOOK", help="As listed by `recitara trash`, or its title.")
]


def remove(ctx: typer.Context, project: ProjectArg, as_json: JsonOption = False) -> None:
    """Move a book to Recitara's trash, with its cast, recordings and finished files.

    It can be put back, and takes as much space as before until you empty the trash. Files that
    you saved elsewhere stay where they are.
    """
    run = session(ctx)
    book = run.studio.trash.discard(project)
    if as_json:
        run.print_json(book)
        return
    run.out.print(f"“{book.title}” is in the trash now: {book.path}", soft_wrap=True)
    run.note(
        f"Put it back: recitara trash restore {book.project}\n"
        f"It still takes {size(book.size)}. To free them, delete it for good: "
        f"recitara trash empty {book.project}"
    )


@app.callback(invoke_without_command=True)
def trash(ctx: typer.Context, as_json: JsonOption = False) -> None:
    """List the books in the trash, the latest first, and the space they take."""
    if ctx.invoked_subcommand is not None:
        return
    run = session(ctx)
    contents = run.studio.trash.contents()
    if as_json:
        run.print_json(contents)
    elif not contents.size:
        run.out.print("The trash is empty.")
    else:
        run.out.print(_table(contents))
        run.out.print(f"\n{size(contents.size)} in {contents.folder}", soft_wrap=True)
        run.note("Put one back: recitara trash restore BOOK\nFree the space: recitara trash empty")


@app.command()
def restore(ctx: typer.Context, book: BookArg, as_json: JsonOption = False) -> None:
    """Put a book back among the others, as it was."""
    run = session(ctx)
    found = run.studio.trash.contents().find(book)
    project = run.studio.trash.restore(found.entry)
    if as_json:
        run.print_json(project)
        return
    called = f" It is called {project.id} now." if project.id != found.project else ""
    run.out.print(f"“{found.title}” is back.{called}")


@app.command()
def empty(
    ctx: typer.Context,
    book: Annotated[
        str | None, typer.Argument(metavar="BOOK", help="Only this one. Without: all of them.")
    ] = None,
    yes: YesOption = False,
) -> None:
    """Delete everything in the trash, or one book, for good. Asks before it does."""
    run = session(ctx)
    contents = run.studio.trash.contents()
    if not contents.size:
        run.out.print("The trash is empty.")
        return
    found = contents.find(book) if book is not None else None
    books = count(len(contents.books), "book") if contents.books else "what is left over there"
    what = f"“{found.title}”" if found else books
    freed = found.size if found else contents.size
    if not yes:
        _ask(run, f"Delete {what} for good and free {size(freed)}? This cannot be undone.")
    run.studio.trash.empty(found.entry if found else None)
    run.out.print(f"Deleted {what}. {size(freed)} are free again.")


def _ask(run: Session, question: str) -> None:
    if not _somebody_is_there():
        raise typer.BadParameter(f"{question} Nobody is here to answer, so say --yes.")
    if not typer.confirm(question):
        run.out.print("Nothing was deleted.")
        raise typer.Exit


def _somebody_is_there() -> bool:
    return sys.stdin.isatty()


def _table(contents: Trash) -> Table:
    table = Table("Book", "Title", "Removed", box=None, pad_edge=False)
    table.add_column("Size", justify="right")
    copies = Counter(book.project for book in contents.books)
    for book in contents.books:
        name = book.entry if copies[book.project] > 1 else book.project
        when = f"{book.discarded_at.astimezone():%d %b %Y %H:%M}"
        table.add_row(name, book.title, when, size(book.size))
    return table
