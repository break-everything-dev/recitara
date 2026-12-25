"""Entry point of the ``recitara`` command."""

from collections.abc import Callable
from typing import Annotated, Any

import typer

from recitara import __version__
from recitara.cli import (
    book,
    cast,
    chapters,
    checks,
    config,
    engines,
    gutenberg,
    jobs,
    lines,
    menu_entry,
    people,
    script,
    service,
    sounds,
    steps,
    stretches,
    trash,
    voices,
)
from recitara.cli.doctor import doctor
from recitara.cli.downloads import download
from recitara.cli.licences import licences
from recitara.cli.make import make
from recitara.cli.session import PoliteGroup, session
from recitara.cli.settings import settings
from recitara.cli.trash import remove
from recitara.cli.uninstall import uninstall
from recitara.cli.window import open_window, show_window
from recitara.cli.words import words


class _Commands(PoliteGroup):
    """Lists the commands in the order of ``_COMMANDS``, and not single ones before groups."""

    def list_commands(self, ctx: Any) -> list[str]:
        """Return the names of all commands."""
        names = super().list_commands(ctx)
        return sorted(names, key=lambda n: _ORDER.index(n) if n in _ORDER else len(_ORDER))


app = typer.Typer(
    cls=_Commands,
    help="Turn books into full-cast audiobooks, word for word.",
    epilog="Without a command, Recitara opens its window.",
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
    session(ctx).debug = debug
    if ctx.invoked_subcommand is None:
        show_window([])


_ADDED = (people, voices, stretches, lines, sounds)
"""Modules that add their commands to ``cast.app`` and ``script.app`` when they are imported."""

_MAKE, _CORRECT, _BOOKS, _PROGRAM = "Make a book", "Correct it", "Books and files", "The program"

_COMMANDS: dict[str, tuple[Callable[..., None] | tuple[str, typer.Typer], ...]] = {
    _MAKE: (make, steps.new, steps.analyse, steps.render, ("check", checks.app), steps.export),
    _CORRECT: (
        ("book", book.app),
        ("chapters", chapters.app),
        ("cast", cast.app),
        ("script", script.app),
        words,
        settings,
    ),
    _BOOKS: (steps.projects, remove, ("trash", trash.app), ("gutenberg", gutenberg.app)),
    _PROGRAM: (
        open_window,
        ("jobs", jobs.app),
        ("engines", engines.app),
        ("config", config.app),
        download,
        doctor,
        licences,
        ("service", service.app),
        ("menu-entry", menu_entry.app),
        uninstall,
    ),
}
"""By what somebody wants to do, in the order `recitara --help` shows them."""

_ORDER: list[str] = []

for _panel, _commands in _COMMANDS.items():
    for _command in _commands:
        if isinstance(_command, tuple):
            _name = _command[0]
            app.add_typer(_command[1], name=_name, rich_help_panel=_panel)
        else:
            _name = "open" if _command is open_window else _command.__name__
            # A value may begin with a minus, and must not be taken for an option.
            _lenient = {"ignore_unknown_options": _command is settings}
            app.command(_name, rich_help_panel=_panel, context_settings=_lenient)(_command)
        _ORDER.append(_name)
