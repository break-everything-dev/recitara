"""``recitara config``: the defaults for new projects, and keys."""

import sys
from typing import Annotated

import typer

from recitara.cli import tables
from recitara.cli.options import JsonOption
from recitara.cli.session import session
from recitara.contract.errors import InvalidChangeError
from recitara.contract.services import Preferences
from recitara.contract.settings import in_words, list_settings, understand

app = typer.Typer(help="Show or change your defaults and keys.")


@app.callback(invoke_without_command=True)
def config(ctx: typer.Context, as_json: JsonOption = False) -> None:
    """Show your defaults, what each one does and what it takes; and which keys are set.

    New books start with them. `recitara settings BOOK` has the choices for one book.
    """
    if ctx.invoked_subcommand is not None:
        return
    run = session(ctx)
    current = run.studio.services.config()
    if as_json:
        run.print_json(current)
        return
    chosen = Preferences(**current.model_dump(include=set(Preferences.model_fields)))
    run.out.print(tables.settings(list_settings(chosen, Preferences())))
    run.out.print()
    for name, state in current.keys.items():
        run.out.print(f"{'key ' + name:22}{state or 'not set'}")


@app.command("set")
def set_value(
    ctx: typer.Context,
    name: Annotated[
        str,
        typer.Argument(help="`recitara config` lists them, with what they do and what they take."),
    ],
    value: Annotated[str, typer.Argument(help='The new value; "" for nothing.')],
) -> None:
    """Change one default. New books start with it; those you have keep what they have."""
    try:
        chosen = understand(Preferences, name, value)
    except InvalidChangeError as error:
        raise typer.BadParameter(str(error)) from error
    run = session(ctx)
    run.studio.services.update_config({name: chosen})
    run.out.print(f"{name} is now {in_words(chosen) or 'empty'}.")


@app.command("key")
def set_key(
    ctx: typer.Context,
    service: Annotated[str, typer.Argument(help="E.g. anthropic, openai or elevenlabs.")],
    forget: Annotated[bool, typer.Option("--forget", help="Delete the key.")] = False,
) -> None:
    """Store a key. It is asked for, or read from a pipe, but never taken as an argument.

    Arguments end up in the shell's history and in the list of processes.
    """
    run = session(ctx)
    if forget:
        key = ""
    elif sys.stdin.isatty():
        key = typer.prompt(f"Key for {service}", hide_input=True)
    else:
        key = sys.stdin.readline()
        if not key.strip():
            raise typer.BadParameter("No key arrived on standard input.")
    run.studio.services.update_config({}, {service: key})
    run.out.print(f"The key for {service} was {'deleted' if forget else 'stored'}.")
