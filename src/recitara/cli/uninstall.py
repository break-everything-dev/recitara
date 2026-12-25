"""``recitara uninstall``: leave a computer the way it was before."""

import sys
from collections.abc import Sequence
from typing import Annotated

import typer
from filelock import FileLock, Timeout
from rich.table import Table

from recitara.cli.service import stop
from recitara.cli.session import Session, session
from recitara.contract.errors import BusyError
from recitara.extras import removal_advice
from recitara.paths import home_dir
from recitara.ports import RecitaraError
from recitara.project.belongings import Belonging, books, everything_else

_LOOK_THERE = "Look there for entries called “Recitara” and delete them."


def uninstall(
    ctx: typer.Context,
    with_books: Annotated[
        bool, typer.Option("--with-books", help="Delete your books and audiobooks as well.")
    ] = False,
    yes: Annotated[bool, typer.Option("--yes", help="Do not ask.")] = False,
) -> None:
    """Delete what Recitara keeps on this computer. Your books stay unless you say otherwise.

    Shows everything first and asks. That covers the data folder, the stored keys, the entry in the
    menu and the cache of the window. Deleting the program itself is the last step, and yours.
    """
    run = session(ctx)
    _nobody_at_work(ctx, run)
    going = [*everything_else(), *_menu_entry(), *(books() if with_books else [])]
    staying = [] if with_books else books()
    keys = run.studio.config.load()
    kept_by = run.studio.config.key_store
    if going:
        run.out.print(_listed("This goes", going))
    if keys.keys:
        run.out.print(f"\nKeys that go with the data folder: {', '.join(sorted(keys.keys))}.")
    stored = ", ".join(keys.keys_in_store)
    if stored and kept_by:
        run.out.print(f"\nKeys that go from {kept_by}: {stored}.")
    elif stored:
        run.warn(
            [
                f"These keys stay in the credential store of your system, which cannot be reached "
                f"from here: {stored}. {_LOOK_THERE}"
            ]
        )
    if staying:
        run.out.print()
        run.out.print(_listed("This stays, unless you add --with-books", staying))
    if not (going or stored):
        run.out.print("There is nothing of Recitara's to delete.")
    elif yes or _agreed():
        _delete(run, going, bool(stored and kept_by))
    else:
        raise typer.Exit(1)
    run.out.print(f"\nThe program itself is still there. {removal_advice()}", soft_wrap=True)


def _agreed() -> bool:
    if not sys.stdin.isatty():
        raise RecitaraError("Nothing was deleted. Add --yes to go ahead without a question.")
    return typer.confirm("\nDelete it?")


def _delete(run: Session, going: Sequence[Belonging], has_keys: bool) -> None:
    if has_keys:
        try:
            run.studio.config.forget_keys()
        except RecitaraError as error:
            run.warn([f"{error} {_LOOK_THERE}"])
    failed = []
    for one in going:
        try:
            one.delete()
        except OSError as error:
            failed.append(f"{one.path}: {error.strerror or error}")
    # Forgetting the keys has written the defaults and their lock again.
    for one in everything_else():
        if one.path.name in {"config.json", ".config.lock"}:
            one.path.unlink(missing_ok=True)
    home = home_dir()
    if home.is_dir() and not any(home.iterdir()):
        home.rmdir()
    if failed:
        raise RecitaraError("This could not be deleted:\n" + "\n".join(failed))
    run.out.print("Done.")


def _nobody_at_work(ctx: typer.Context, run: Session) -> None:
    """End the service, unless it is recording, and make sure that the window is closed."""
    window = home_dir() / ".window.lock"
    if window.exists():
        try:
            FileLock(window).acquire(timeout=0).lock.release()
        except Timeout:
            raise BusyError("Recitara's window is open. Quit it first.") from None
    if run.running_service() is not None:
        stop(ctx, now=False)


def _menu_entry() -> list[Belonging]:
    from recitara.desktop.menu_entry import menu_entry_files

    return [Belonging(path, "the entry in the menu") for path in menu_entry_files()]


def _listed(title: str, belongings: Sequence[Belonging]) -> Table:
    table = Table(title, "Where", "Size", box=None, pad_edge=False)
    table.columns[2].justify = "right"
    for one in belongings:
        if one.what:
            table.add_row(one.what, str(one.path), _size(one.size()))
    return table


def _size(amount: int) -> str:
    if amount < 1_000_000:
        return f"{max(1, round(amount / 1000))} KB"
    return f"{amount / 1e6:.0f} MB" if amount < 1e9 else f"{amount / 1e9:.1f} GB"
