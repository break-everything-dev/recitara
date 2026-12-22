"""``recitara engines``: see, install, remove and try speech engines."""

import tempfile
import time
from pathlib import Path
from typing import Annotated

import typer
from rich.table import Table
from rich.text import Text

from recitara.cli.display import showing_progress
from recitara.cli.options import JsonOption
from recitara.cli.session import Session, session
from recitara.project.listening import to_wav

app = typer.Typer(help="See, install, remove and try speech engines.")

EngineArg = Annotated[str, typer.Argument(help="Engine id, as shown by `recitara engines`.")]
_SENTENCE = "The quick brown fox jumps over the lazy dog, and nobody in the house wakes up."


@app.callback(invoke_without_command=True)
def engines(ctx: typer.Context) -> None:
    """See, install, remove and try speech engines."""
    if ctx.invoked_subcommand is None:
        _print(session(ctx))


@app.command("list")
def list_engines(
    ctx: typer.Context,
    licences: Annotated[
        bool, typer.Option("--licences", help="What you may do with the finished audio.")
    ] = False,
    as_json: JsonOption = False,
) -> None:
    """List every engine and whether it can be used."""
    run = session(ctx)
    if as_json:
        run.print_json(run.studio.services.engines())
    elif licences:
        for entry in run.studio.services.engines():
            run.out.print(f"{entry.info.id}: {entry.info.licence}", soft_wrap=True)
    else:
        _print(run)


def _print(run: Session) -> None:
    table = Table("Engine", "Kind", "Ready", "About", box=None, pad_edge=False)
    needed = []
    for entry in run.studio.services.engines():
        info, status = entry.info, entry.status
        ready = Text("yes", style="green") if status.available else Text("no", style="yellow")
        table.add_row(info.id, info.tier.value, ready, info.summary)
        if not status.available:
            needed.append(f"{info.id}: {status.reason} {status.fix}".strip())
    run.out.print(table)
    if needed:
        # Below the table and not wrapped, so that addresses and commands can be copied.
        run.out.print("\nWhat the others need:")
        for line in needed:
            run.out.print(f"  {line}", soft_wrap=True)
    run.note("\nLicences: recitara engines list --licences")


@app.command()
def install(ctx: typer.Context, engine: EngineArg) -> None:
    """Install an engine into an environment of its own."""
    run = session(ctx)
    with showing_progress(run.err) as progress:
        run.studio.services.install_engine(engine, progress)
    run.out.print(f"Installed. Try it with: recitara engines test {engine}")


@app.command()
def remove(ctx: typer.Context, engine: EngineArg) -> None:
    """Delete what the installation created."""
    run = session(ctx)
    run.studio.services.remove_engine(engine)
    run.out.print(f"Removed {engine}.")


@app.command("test")
def try_engine(
    ctx: typer.Context,
    engine: EngineArg,
    text: Annotated[str, typer.Option(help="What to say.")] = _SENTENCE,
    out: Annotated[
        Path | None, typer.Option(help="Where to write the WAV file. Default: a temporary folder.")
    ] = None,
) -> None:
    """Let an engine say a sentence and measure how fast it is here."""
    run = session(ctx)
    began = time.perf_counter()
    clip = run.studio.services.try_engine(engine, text)
    took = time.perf_counter() - began
    file = out or Path(tempfile.gettempdir()) / f"recitara-{engine}.wav"
    file.write_bytes(to_wav(clip))
    run.out.print(
        f"{clip.duration_s:.1f} s of speech in {took:.1f} s, loading included "
        f"({clip.duration_s / took:.1f} times as fast as speaking)."
    )
    run.out.print(str(file), soft_wrap=True)
