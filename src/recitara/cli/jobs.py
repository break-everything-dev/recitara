"""``recitara jobs``: what is going on in the background, whoever started it."""

from collections.abc import Sequence
from typing import Annotated

import typer
from rich.table import Table
from rich.text import Text

from recitara.cli.display import showing, time_left
from recitara.cli.following import raise_failure
from recitara.cli.options import JsonOption
from recitara.cli.session import Session, session
from recitara.contract.errors import NotFoundError
from recitara.contract.jobs import Job, JobState
from recitara.ports import RecitaraError

app = typer.Typer(help="See, follow and stop what goes on in the background.")

JobArg = Annotated[
    str | None,
    typer.Argument(metavar="[ID]", help="Its beginning is enough. Not needed if there is one."),
]
_RECENT = 10


@app.callback(invoke_without_command=True)
def jobs(
    ctx: typer.Context,
    everything: Annotated[
        bool, typer.Option("--all", help="Not only the latest finished ones.")
    ] = False,
    as_json: JsonOption = False,
) -> None:
    """List what is running, waiting and recently finished, newest first."""
    if ctx.invoked_subcommand is not None:
        return
    run = session(ctx)
    found = _known_jobs(run)
    active = [job for job in found if not job.finished]
    if not everything:
        found = [*active, *[job for job in found if job.finished][:_RECENT]]
    if as_json:
        run.print_json(found)
        return
    if found:
        run.out.print(_table(found))
        for job in found:
            if job.error and not job.interrupted:
                run.out.print(f"\n{job.id}  {job.error}", soft_wrap=True)
    if not active:
        run.out.print("\nNothing is going on right now." if found else "There were no jobs yet.")


@app.command()
def watch(ctx: typer.Context, job: JobArg = None) -> None:
    """Follow a job until it is finished. Ctrl+C ends the watching, not the job."""
    run = session(ctx)
    chosen = _choose(run, job)
    with showing(run.err) as show:
        try:
            for state in run.client.follow(chosen.id):
                show(chosen := state)
        except KeyboardInterrupt:
            run.note(f"\nIt goes on in the background. To stop it: recitara jobs stop {chosen.id}")
            return
    raise_failure(chosen)
    if chosen.result:
        run.out.print(chosen.result.summary)
        run.warn(chosen.result.warnings)
    else:
        run.out.print("Done.")


@app.command()
def stop(ctx: typer.Context, job: JobArg = None) -> None:
    """Stop a job. What it has finished is kept, and it can be started again."""
    run = session(ctx)
    chosen = _choose(run, job)
    state = run.client.cancel(chosen.id)
    if not state.finished:
        run.note("Stopping after the current step …")
        state = run.client.finish(chosen.id)
    if state.state is JobState.CANCELLED:
        run.out.print(f"Stopped {state.kind.words} “{state.subject}”. Finished work is kept.")
    else:
        run.out.print("It was finished already.")


def _known_jobs(run: Session) -> list[Job]:
    if client := run.running_service():
        return client.jobs()
    # Nothing can be running then, and starting a service only to hear that takes a while.
    from recitara.project.journal import journal_file, read_journal

    return read_journal(journal_file())[::-1]


def _choose(run: Session, start: str | None) -> Job:
    """Find the job that is meant: by the beginning of its id, or the only one there is."""
    client = run.running_service()
    active = [job for job in client.jobs() if not job.finished] if client else []
    if start is not None:
        active = [job for job in active if job.id.startswith(start)]
        if not active:
            raise NotFoundError(f"There is no job “{start}” running or waiting.")
    if not active:
        raise NotFoundError("Nothing is running or waiting.")
    if len(active) > 1:
        named = ", ".join(f"{j.id} ({j.kind.words} “{j.subject}”)" for j in reversed(active))
        raise RecitaraError(f"Which one? {named}.")
    return active[0]


def _table(found: Sequence[Job]) -> Table:
    table = Table(box=None, pad_edge=False)
    for name in ("Job", "What", "State"):
        table.add_column(name, no_wrap=True)
    table.add_column("")
    for job in found:
        what = f"{job.kind.words} “{job.subject}”"
        table.add_row(job.id, what, _state(job), _cut(_remark(job)))
    return table


def _cut(remark: str) -> Text:
    """Let the least important column give way in a narrow terminal, not the others."""
    return Text(remark, style="dim", no_wrap=True, overflow="ellipsis")


def _state(job: Job) -> Text:
    match job.state:
        case JobState.QUEUED:
            return Text("waiting", style="yellow")
        case JobState.RUNNING if job.question:
            return Text("needs an answer from you", style="yellow")
        case JobState.RUNNING:
            # Without the number of the step: in 80 columns, the time left matters more.
            part = f"{job.step.kind.words}, " if job.step else ""
            return Text(f"{part}{job.share:.0%}", style="green")
        case JobState.SUCCEEDED:
            return Text("done")
        case JobState.CANCELLED:
            return Text("stopped")
        case JobState.FAILED:
            return Text("interrupted" if job.interrupted else "failed", style="red")


def _remark(job: Job) -> str:
    if job.state is JobState.RUNNING:
        return time_left(job) or job.message
    if job.finished_at is None:
        return job.message
    when = f"{job.finished_at.astimezone():%d %b %H:%M}"
    return f"{when}  {job.result.summary}" if job.result else when
