"""``recitara licences``: what Recitara is made of, and on what terms."""

from typing import Annotated

import typer
from rich.table import Table

from recitara.cli.options import JsonOption
from recitara.cli.session import session
from recitara.contract.errors import NotFoundError
from recitara.licences import components


def licences(
    ctx: typer.Context,
    name: Annotated[
        str | None, typer.Argument(help="Show the whole licence of this part, e.g. numpy.")
    ] = None,
    as_json: JsonOption = False,
) -> None:
    """List everything this installation of Recitara is made of, with its licence.

    What you may do with the finished audio depends on the speech engine; see
    `recitara engines list --licences`.
    """
    run = session(ctx)
    parts = components()
    if name is not None:
        found = next((p for p in parts if p.name.casefold() == name.casefold()), None)
        if found is None:
            raise NotFoundError(f"Recitara has no part “{name}”. See: recitara licences")
        # As its authors wrote it, line by line.
        typer.echo(found.text())
        return
    if as_json:
        run.print_json(
            {
                "components": [
                    {"name": p.name, "version": p.version, "licence": p.licence, "use": p.use}
                    for p in parts
                ]
            }
        )
        return
    table = Table("Name", "Version", "Licence", "What it is for", box=None, pad_edge=False)
    for part in parts:
        table.add_row(part.name, part.version, part.licence or "see the text", part.use)
    run.out.print(table)
    run.note("\nThe whole text of one: recitara licences NAME")
