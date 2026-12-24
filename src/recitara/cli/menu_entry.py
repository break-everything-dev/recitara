"""``recitara menu-entry``: the window in the menu of the desktop."""

import typer

from recitara.cli.session import session

app = typer.Typer(help="Put the window into the menu of your desktop, or take it out again.")


@app.command()
def add(ctx: typer.Context) -> None:
    """Add Recitara to the menu, for you only."""
    from recitara.desktop.menu_entry import add_menu_entry

    path = add_menu_entry()
    session(ctx).out.print(f"Recitara is in your menu now. The entry is {path}")


@app.command()
def remove(ctx: typer.Context) -> None:
    """Take Recitara out of the menu again."""
    from recitara.desktop.menu_entry import remove_menu_entry

    known = remove_menu_entry()
    session(ctx).out.print("The menu entry is gone." if known else "There was no menu entry.")
