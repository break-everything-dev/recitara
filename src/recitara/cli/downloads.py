"""``recitara download``, and the question that comes before a job that needs the internet."""

import sys
from collections.abc import Sequence
from typing import Annotated

import typer
from rich.table import Table
from rich.text import Text

from recitara.cli.following import announce, stay_with
from recitara.cli.options import BackgroundOption, JsonOption
from recitara.cli.session import Session, session
from recitara.contract.downloads import (
    EVERYTHING,
    LISTENING,
    SOUNDS,
    Announcement,
    Download,
    megabytes,
)
from recitara.contract.errors import BugError
from recitara.contract.keys import OFFLINE_VARIABLE
from recitara.contract.wording.format import capitalise, join
from recitara.domain.engine import EngineTier
from recitara.extras import recitara_command
from recitara.internet import how_to_go_online, is_offline
from recitara.ports import RecitaraError


def download(
    ctx: typer.Context,
    what: Annotated[
        list[str] | None,
        typer.Argument(
            help="listening, sounds, catalogue, voices (of the engine new books start with), the "
            "id of any engine, or all. Without it, everything there is is listed."
        ),
    ] = None,
    background: BackgroundOption = False,
    as_json: JsonOption = False,
) -> None:
    """Fetch from the internet in advance what Recitara may need later.

    Afterwards books can be made without a connection.
    """
    run = session(ctx)
    if not what:
        _show(run, as_json=as_json)
        return
    wanted = list(dict.fromkeys(what))
    if EVERYTHING in wanted:
        wanted = [item.id for item in run.client.downloads() if not item.here]
        if not wanted:
            run.out.print("Everything is on this computer already.")
    names = {item.id: item.name for item in run.client.downloads()}
    failures = []
    for one in wanted:
        agree_on_download(run, one, yes=True)  # It was asked for by name. Only say what it means.
        job = run.client.download(one)
        if background:
            announce(run, job, as_json=as_json)
            continue
        try:
            stay_with(run, job)
        except BugError:
            raise
        except RecitaraError as error:
            failures.append(str(error))  # The others may come from somebody who answers.
        else:
            run.out.print(f"On this computer now: {names.get(job.subject, one)}.")
    if failures:
        raise RecitaraError("\n".join(failures))


def _show(run: Session, *, as_json: bool) -> None:
    found = run.client.downloads()
    if as_json:
        run.print_json(found)
        return
    table = Table("Name", "What it is", "State", "Size", "From", box=None, pad_edge=False)
    for item in found:
        state = Text("here", style="green") if item.here else Text("not here", style="yellow")
        if item.state:
            state = Text(item.state, style=state.style)
        about = f"{capitalise(item.name)}. {item.about}"
        table.add_row(item.id, about, state, megabytes(item.size_mb), join(item.hosts))
    run.out.print(table)
    if is_offline():
        run.warn([f"Recitara is set to stay offline. {how_to_go_online()}"])
    elif not all(item.here for item in found):
        run.note(
            f"\nFetch one with: {recitara_command('download NAME')}, or everything with: "
            f"{recitara_command('download all')}"
        )


def agree_on_downloads(run: Session, coming: Announcement, *, yes: bool) -> None:
    """Say what a job is going to fetch. Whoever sits at the terminal is asked, once.

    A script is not: it was told to do the work, and nobody is there to answer.
    """
    run.warn(coming.notes)
    if coming.downloads and not _is_agreed(run, coming.downloads, yes=yes):
        raise RecitaraError(_how_to_do_without(run, coming))


def agree_on_download(run: Session, what: str, *, yes: bool, without: str = "") -> None:
    """Do the same for one thing that a command is about, by its name in `recitara download`.

    ``without`` says what somebody can do who does not agree.
    """
    item = None if is_offline() else run.studio.downloads.about(what)
    if item is None or (item.here and not item.state):
        return
    if item.here:  # The old one still does, so there is nothing to decide.
        run.note(f"{item.state}: {item.amount}.")
    elif not _is_agreed(run, [item], yes=yes):
        raise RecitaraError(f"Nothing was downloaded. {without}".strip())


def _is_agreed(run: Session, items: Sequence[Download], *, yes: bool) -> bool:
    run.err.print("Not on this computer yet, so it has to be downloaded:")
    for item in items:
        run.err.print(f"  {item.line}", soft_wrap=True)
    if yes or not _somebody_is_there(run):
        return True
    these = "these" if len(items) > 1 else "it"
    return typer.confirm(f"Download {these} now?", default=True, err=True)


def _somebody_is_there(run: Session) -> bool:
    return run.err.is_terminal and sys.stdin.isatty()


def _how_to_do_without(run: Session, refused: Announcement) -> str:
    """Name what works right now, as options for the same command."""
    ids = {item.id for item in refused.downloads}
    engines = run.studio.services.engines()
    ways = []
    if ids & {entry.info.id for entry in engines}:
        local = [
            e.info for e in engines if e.info.tier is not EngineTier.REMOTE and e.status.available
        ]
        ways = [
            (f"--set engine={info.id}", f"{info.name}, which is on this computer") for info in local
        ]
    if SOUNDS in ids:
        ways.append(("--set soundscape.enabled=off", "no background sounds"))
    if LISTENING in ids:
        ways.append(("--set validation.enabled=off", "the recording is not checked"))
    lines = [f"  {option:30}{about}" for option, about in ways]
    lines.append(f"  {OFFLINE_VARIABLE + '=1':30}before the command: only what is on this computer")
    return "\n".join(["Nothing was downloaded or started. To do without:", *lines])
