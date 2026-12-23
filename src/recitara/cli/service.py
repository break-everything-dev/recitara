"""``recitara service``: the process that does the work."""

from typing import Annotated

import typer

from recitara.cli.options import JsonOption
from recitara.cli.session import session

app = typer.Typer(help="See or end the process that does the work in the background.")


@app.callback(invoke_without_command=True)
def service(ctx: typer.Context, as_json: JsonOption = False) -> None:
    """Say whether the background service is running and what it is doing."""
    if ctx.invoked_subcommand is not None:
        return
    from recitara.client import ServiceGoneError, connect

    run = session(ctx)
    try:
        client = connect(start=False)
    except ServiceGoneError as error:
        run.out.print(f"{error} It starts by itself when there is something to do.")
        return
    health = client.health()
    if as_json:
        run.print_json(health)
        return
    active = [job for job in client.jobs() if not job.finished]
    run.out.print(f"Running: version {health.version}, process {health.pid}.")
    run.out.print("Nothing to do." if not active else f"{len(active)} at work or waiting.")


@app.command()
def stop(
    ctx: typer.Context,
    now: Annotated[
        bool, typer.Option("--now", help="Even if it is at work. Finished work is kept.")
    ] = False,
) -> None:
    """End the background service."""
    from recitara.client import ServiceGoneError, connect

    run = session(ctx)
    try:
        connect(start=False).quit(stop_work=now)
    except ServiceGoneError as error:
        run.out.print(str(error))
    else:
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
    run.out.print("Running. Press Ctrl+C to stop.")
    serve(idle_s=float("inf") if idle is None else idle * 60)
    run.out.print("Stopped.")
