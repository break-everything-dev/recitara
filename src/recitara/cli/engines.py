"""``recitara engines``: see, install, remove and try speech engines."""

import os
import tempfile
import time
from pathlib import Path
from typing import Annotated

import typer
from rich.table import Table
from rich.text import Text

from recitara.cli.downloads import agree_on_download
from recitara.cli.following import announce, stay_with
from recitara.cli.options import BackgroundOption, DownloadOption, JsonOption
from recitara.cli.session import Session, session
from recitara.contract.downloads import megabytes
from recitara.contract.wording.format import join
from recitara.contract.wording.trying import how_fast
from recitara.extras import recitara_command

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
    needed, coming = [], []
    for entry in run.studio.services.engines():
        info, status = entry.info, entry.status
        ready = Text("yes", style="green") if status.available else Text("no", style="yellow")
        if status.fetched_when_needed:
            ready = Text("on first use", style="green")
            coming.append(
                f"{info.id}: the first recording downloads {megabytes(info.download_mb)} from "
                f"{join(info.hosts)}. In advance: {recitara_command(f'download {info.id}')}"
            )
        table.add_row(info.id, info.tier.value, ready, info.summary)
        if not status.is_at_hand:
            needed.append(f"{info.id}: {status.reason} {status.fix}".strip())
    run.out.print(table)
    if coming:
        run.out.print("\nNot on this computer yet:")
        for line in coming:
            run.out.print(f"  {line}", soft_wrap=True)
    if needed:
        # Below the table and not wrapped, so that addresses and commands can be copied.
        run.out.print("\nWhat the others need:")
        for line in needed:
            run.out.print(f"  {line}", soft_wrap=True)
    run.note("\nLicences: recitara engines list --licences")


@app.command()
def install(
    ctx: typer.Context,
    engine: EngineArg,
    yes: DownloadOption = False,
    background: BackgroundOption = False,
) -> None:
    """Install an engine into an environment of its own.

    Says first how much is downloaded for it, and from whom.
    """
    run = session(ctx)
    without = f"`{recitara_command('engines')}` shows which are ready to be used."
    agree_on_download(run, engine, yes=yes, without=without)
    job = run.client.install_engine(engine)
    if background:
        announce(run, job, as_json=False)
        return
    stay_with(run, job)
    run.out.print(f"Installed. Try it with: recitara engines test {engine}")


@app.command()
def remove(ctx: typer.Context, engine: EngineArg) -> None:
    """Delete everything the installation brought: packages, voices and models."""
    run = session(ctx)
    run.client.remove_engine(engine)
    run.out.print(f"Removed {engine}.")


@app.command("test")
def try_engine(
    ctx: typer.Context,
    engine: EngineArg,
    text: Annotated[str, typer.Option(help="What to say.")] = _SENTENCE,
    out: Annotated[
        Path | None,
        typer.Option(help="Where to write the WAV file. Default: a new file among temporary ones."),
    ] = None,
) -> None:
    """Let an engine say a sentence and measure how fast it is here."""
    run = session(ctx)
    client = run.client  # Reached before the clock starts.
    began = time.perf_counter()
    recording = client.try_engine(engine, text)
    took = time.perf_counter() - began
    file = out or _new_file(engine)
    file.write_bytes(recording)
    run.out.print(how_fast(recording, took))
    run.out.print(str(file), soft_wrap=True)
    if out is None:
        run.note("Keep it or delete it: Recitara does not need it.")


def _new_file(engine: str) -> Path:
    """Create a file that nobody else could have put there or can read."""
    handle, name = tempfile.mkstemp(prefix=f"recitara-{engine}-", suffix=".wav")
    os.close(handle)
    return Path(name)
