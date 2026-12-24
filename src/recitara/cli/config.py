"""``recitara config``: the defaults for new projects, and keys."""

import sys
from typing import Annotated

import typer
from pydantic import ValidationError

from recitara.cli.options import JsonOption
from recitara.cli.session import session
from recitara.contract.services import Preferences

app = typer.Typer(help="Show or change your defaults and keys.")


@app.callback(invoke_without_command=True)
def config(ctx: typer.Context, as_json: JsonOption = False) -> None:
    """Show your defaults. Keys are never shown, only whether they are set."""
    if ctx.invoked_subcommand is not None:
        return
    run = session(ctx)
    current = run.studio.services.config()
    if as_json:
        run.print_json(current)
        return
    for name in Preferences.model_fields:
        value = getattr(current, name)
        run.out.print(f"{name:22}{'' if value is None else value}")
    for name, state in current.keys.items():
        run.out.print(f"{'key ' + name:22}{state or 'not set'}")


@app.command("set")
def set_value(
    ctx: typer.Context,
    name: Annotated[str, typer.Argument(help="As shown by `recitara config`.")],
    value: Annotated[str, typer.Argument(help="The new value; empty for none.")],
) -> None:
    """Change one default."""
    if name not in Preferences.model_fields:
        raise typer.BadParameter(f"Known names: {', '.join(Preferences.model_fields)}.")
    empty = value == "" and Preferences.model_fields[name].default is None
    run = session(ctx)
    try:
        run.studio.services.update_config({name: None if empty else value})
    except ValidationError as error:
        raise typer.BadParameter(error.errors()[0]["msg"]) from error
    run.out.print(f"{name} is now {value or 'empty'}.")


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
