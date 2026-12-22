"""Entry point of the ``recitara`` command."""

from collections.abc import Callable
from typing import Annotated

import typer

from recitara import __version__
from recitara.cli import cast, config, engines, gutenberg, script, steps
from recitara.cli.doctor import doctor
from recitara.cli.make import make
from recitara.cli.serve import run_server, serve
from recitara.cli.session import PoliteGroup, session

app = typer.Typer(
    cls=PoliteGroup,
    help="Turn books into full-cast audiobooks, word for word.",
    epilog="Without a command, Recitara starts the web app.",
    pretty_exceptions_enable=False,
)


def _print_version(wanted: bool) -> None:
    if wanted:
        typer.echo(__version__)
        raise typer.Exit


@app.callback(invoke_without_command=True)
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
    run = session(ctx)
    run.debug = debug
    if ctx.invoked_subcommand is None:
        run_server(run)


_COMMANDS: tuple[Callable[..., None], ...] = (
    make,
    serve,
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
