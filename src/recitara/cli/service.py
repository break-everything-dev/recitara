"""``recitara service``: the process that does the work."""

import time
from typing import Annotated

import typer

from recitara.cli.options import JsonOption
from recitara.cli.session import session
from recitara.contract.errors import BusyError

_END_S = 20.0

app = typer.Typer(help="See or end the process that does the work in the background.")


@app.callback(invoke_without_command=True)
def service(ctx: typer.Context, as_json: JsonOption = False) -> None:
    """Say whether the background service is running and what it is doing."""
    if ctx.invoked_subcommand is not None:
        return
    run = session(ctx)
    client = run.running_service()
    if client is None:
        run.out.print("Not running. It starts by itself when there is something to do.")
        return
    health = client.health()
    if as_json:
        run.print_json(health)
        return
    active = [job for job in client.jobs() if not job.finished]
    run.out.print(f"Running: version {health.version}, process {health.pid}.")
    if active:
        run.out.print(f"{len(active)} running or waiting; see: recitara jobs")
    else:
        run.out.print("Nothing to do.")


@app.command()
def stop(
    ctx: typer.Context,
    now: Annotated[
        bool, typer.Option("--now", help="Even if it is at work. Finished work is kept.")
    ] = False,
) -> None:
    """End the background service."""
    run = session(ctx)
    client = run.running_service()
    if client is None:
        run.out.print("It was not running.")
        return
    client.quit(stop_work=now)
    deadline = time.monotonic() + _END_S
    while run.running_service() is not None and time.monotonic() < deadline:
        time.sleep(0.1)
    run.out.print("Stopped.")


@app.command("run")
def run_service(
    ctx: typer.Context,
    idle: Annotated[
        float | None, typer.Option(help="End after so many minutes without anything to do.")
    ] = None,
) -> None:
    """Run the service in this terminal until Ctrl+C. Usually it starts by itself."""
    from recitara.service.run import serve

    run = session(ctx)
    if client := run.running_service():
        raise BusyError(
            f"It is running already, as process {client.health().pid}. End that one first: "
            "recitara service stop"
        )
    run.out.print("Running. Press Ctrl+C to stop.")
    serve(idle_s=float("inf") if idle is None else idle * 60)
    run.out.print("Stopped.")
