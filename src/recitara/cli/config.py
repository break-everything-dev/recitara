"""``recitara config``: the defaults for new projects, and keys."""

import sys
from typing import Annotated

import typer

from recitara.cli import tables
from recitara.cli.options import JsonOption
from recitara.cli.session import session
from recitara.contract.errors import InvalidChangeError, NoKeyStoreError
from recitara.contract.services import Preferences
from recitara.contract.settings import in_words, list_settings, understand
from recitara.project.vault import KeyStoreError

app = typer.Typer(help="Show or change your defaults and keys.")
_FILE = "a file that only you can read"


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
    if any(current.keys.values()):
        run.note(f"\nKeys are kept by {current.key_store or _FILE}.")
    if current.keys_to_move:
        run.note(
            f"Still in {_FILE}: {', '.join(current.keys_to_move)}. The background service takes "
            f"them to {current.key_store} when it starts, if that is not locked."
        )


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
    in_file: Annotated[
        bool,
        typer.Option(
            "--in-file",
            help="Agree to a file only you can read, if this computer has no credential store, or "
            "if that does not answer.",
        ),
    ] = False,
) -> None:
    """Store a key, in the credential store of your system.

    It is asked for, or read from a pipe, but never taken as an argument: arguments end up in the
    shell's history and in the list of processes.
    """
    run = session(ctx)
    if not (forget or in_file or run.studio.services.config().key_store):
        in_file = _agree_to_file(service)
    known = service in run.studio.config.load().key_names
    if forget:
        key = ""
    elif sys.stdin.isatty():
        key = typer.prompt(f"Key for {service}", hide_input=True)
    else:
        key = sys.stdin.readline()
        if not key.strip():
            raise typer.BadParameter("No key arrived on standard input.")
    try:
        kept = run.studio.services.update_config({}, {service: key}, keys_in_file=in_file)
    except KeyStoreError as error:
        if forget:
            raise
        advice = f"Or agree to {_FILE}, with --in-file."
        raise KeyStoreError(f"{error} {advice}") from error
    where = kept.key_store if kept.key_store and service not in kept.keys_to_move else _FILE
    if forget and not known:
        run.out.print(f"There is no key for {service}.")
        if kept.key_store:
            run.note(
                "What a removed Recitara may have left behind is called “Recitara” in "
                f"{kept.key_store}, and can be deleted there."
            )
        return
    run.out.print(f"The key for {service} was {'deleted' if forget else f'given to {where}'}.")


def _agree_to_file(service: str) -> bool:
    """Ask whether a key may lie in a file. Nobody to ask means no."""
    variable = f"RECITARA_{service.upper().replace('-', '_')}_API_KEY"
    if sys.stdin.isatty() and typer.confirm(
        "This computer has no credential store that Recitara can use. Keep the key in a file that "
        "only you can read?"
    ):
        return True
    raise NoKeyStoreError(
        "This computer has no credential store that Recitara can use, so nothing was stored. "
        f"Set {variable} instead, or agree to a file that only you can read with --in-file."
    )
