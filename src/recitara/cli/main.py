"""Entry point of the ``recitara`` command."""

from collections.abc import Callable
from typing import Annotated

import typer

from recitara import __version__
from recitara.cli import cast, config, engines, gutenberg, script, service, steps
from recitara.cli.doctor import doctor
from recitara.cli.make import make
from recitara.cli.session import PoliteGroup, session

app = typer.Typer(
    cls=PoliteGroup,
    help="Turn books into full-cast audiobooks, word for word.",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
)


def _print_version(wanted: bool) -> None:
    if wanted:
        typer.echo(__version__)
        raise typer.Exit


@app.callback()
def main(
    ctx: typer.Context,
    debug: Annotated[
        bool, typer.Option("--debug", help="Show the full traceback if something fails.")
    ] = False,
    version: Annotated[
        bool,
        typer.Option(
            "--version", help="Print the version.", is_eager=True, callback=_print_version
        ),
    ] = False,
) -> None:
    """Turn books into full-cast audiobooks, word for word."""
    session(ctx).debug = debug


_COMMANDS: tuple[Callable[..., None], ...] = (
    make,
    steps.new,
    steps.analyse,
    steps.render,
    steps.check,
    steps.export,
    steps.projects,
    doctor,
)
for _command in _COMMANDS:
    app.command()(_command)
app.add_typer(cast.app, name="cast")
app.add_typer(script.app, name="script")
app.add_typer(gutenberg.app, name="gutenberg")
app.add_typer(engines.app, name="engines")
app.add_typer(config.app, name="config")
app.add_typer(service.app, name="service")
