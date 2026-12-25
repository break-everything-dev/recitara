"""Handing work to the background service and staying with it, or not."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import TypeVar

from recitara.cli.display import showing
from recitara.cli.session import Session
from recitara.contract.consequences import to_do_again
from recitara.contract.errors import BugError
from recitara.contract.jobs import Job, JobState
from recitara.contract.outcomes import Outcome
from recitara.ports import RecitaraError

OutcomeT = TypeVar("OutcomeT", bound=Outcome)


def result_of(run: Session, job: Job, kind: type[OutcomeT]) -> OutcomeT:
    """Stay with a job of ours until it is done, and return what came of it."""
    result = stay_with(run, job).result
    if not isinstance(result, kind):
        raise TypeError(f"a {job.kind.value} job gave {result!r}")
    return result


def stay_with(run: Session, job: Job) -> Job:
    """Show a job of ours until it is done. Ctrl+C stops it; other failures are raised."""
    with showing(run.err) as show:
        try:
            for state in run.client.follow(job.id):
                show(job := state)
        except KeyboardInterrupt:
            # A second Ctrl+C ends the waiting, not the stopping.
            show(run.client.cancel(job.id))
            for state in run.client.follow(job.id):
                show(state)
            raise
    raise_failure(job)
    return job


@contextmanager
def telling_what_follows(run: Session, project: str, *, quiet: bool) -> Iterator[None]:
    """After a change in the block, say which chapters it has put out of date, if any."""
    if quiet:
        yield
        return
    before = run.studio.details.get(project).stages
    yield
    after = run.studio.details.get(project).stages
    if follows := to_do_again(before, after):
        only_files = after.rendered == before.rendered
        command = "export" if only_files else "render"
        run.out.print(f"{follows} Next: recitara {command} {project}", soft_wrap=True)


def raise_failure(job: Job) -> None:
    """Raise what kept a finished job from its result."""
    if job.state is JobState.CANCELLED:
        raise RecitaraError("Somebody stopped it. Run the same command again to go on.")
    if job.state is JobState.FAILED:
        raise BugError(job.error) if job.bug else RecitaraError(job.error)


def announce(run: Session, job: Job, *, as_json: bool) -> None:
    """Say that a job goes on without us, and how to see and stop it."""
    if as_json:
        run.print_json(job)
        return
    begun = "Waiting to start" if job.state is JobState.QUEUED and job.message else "Started"
    run.out.print(f"{begun} {job.kind.words} “{job.subject}” in the background.")
    if job.message:
        run.out.print(job.message)
    run.out.print(f"See how far it is:  recitara jobs watch {job.id}")
    run.out.print(f"Stop it:            recitara jobs stop {job.id}")
