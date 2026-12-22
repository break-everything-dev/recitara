"""One job after the other, visible, stoppable, honest about failures."""

import errno
import logging
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from recitara.ports import Progress, RecitaraError
from recitara.project.errors import BusyError, NotFoundError
from recitara.project.job import JobKind, JobState
from recitara.project.jobs import JobRunner
from recitara.project.outcome import Outcome


@pytest.fixture
def runner(tmp_path: Path) -> Iterator[JobRunner]:
    runner = JobRunner(tmp_path / "jobs.json")
    yield runner
    runner.close()


class Blocker:
    """Work that waits until it is told to go on."""

    def __init__(self) -> None:
        self.started = threading.Event()
        self.go_on = threading.Event()

    def __call__(self, progress: Progress) -> Outcome:
        progress.update("work", 1, 3, "Busy")
        self.started.set()
        while not self.go_on.wait(0.01):
            progress.update("work", 2, 3)
        return Outcome(summary="Done.")


def test_jobs_run_one_after_the_other(runner: JobRunner) -> None:
    first, second = Blocker(), Blocker()
    one = runner.submit(JobKind.RENDER, "emma", first)
    two = runner.submit(JobKind.EXPORT, "emma", second)
    assert first.started.wait(5)
    assert runner.get(one.id).state is JobState.RUNNING
    assert runner.get(two.id).state is JobState.QUEUED
    assert not second.started.is_set()
    first.go_on.set()
    second.go_on.set()
    finished = runner.wait(two.id, 5)
    assert (finished.state, finished.message) == (JobState.SUCCEEDED, "Done.")
    assert [job.id for job in runner.all("emma")] == [two.id, one.id]
    assert runner.all("persuasion") == []


def test_a_running_job_stops_at_its_next_step(runner: JobRunner) -> None:
    work = Blocker()
    job = runner.submit(JobKind.RENDER, "emma", work)
    assert work.started.wait(5)
    runner.cancel(job.id)
    assert runner.wait(job.id, 5).state is JobState.CANCELLED
    assert runner.cancel(job.id).state is JobState.CANCELLED


def test_a_waiting_job_is_cancelled_at_once(runner: JobRunner) -> None:
    first, second = Blocker(), Blocker()
    runner.submit(JobKind.RENDER, "emma", first)
    waiting = runner.submit(JobKind.RENDER, "persuasion", second)
    assert runner.cancel(waiting.id).state is JobState.CANCELLED
    first.go_on.set()
    last = runner.submit(JobKind.EXPORT, "emma", lambda _: None)
    assert runner.wait(last.id, 5).state is JobState.SUCCEEDED
    assert not second.started.is_set()


def test_asking_twice_queues_once_unless_the_request_differs(runner: JobRunner) -> None:
    first = Blocker()
    runner.submit(JobKind.RENDER, "emma", first)
    assert first.started.wait(5)
    one = runner.submit(JobKind.RENDER, "emma", lambda _: None, request="all")
    again = runner.submit(JobKind.RENDER, "emma", lambda _: None, request="all")
    other = runner.submit(JobKind.RENDER, "emma", lambda _: None, request="chapter 1")
    assert one.id == again.id != other.id
    first.go_on.set()


def test_explained_failures_are_told_as_they_are(runner: JobRunner) -> None:
    def fail(_: Progress) -> None:
        raise RecitaraError("The voice broke.")

    def full(_: Progress) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")

    job = runner.wait(runner.submit(JobKind.RENDER, "emma", fail).id, 5)
    assert (job.state, job.error) == (JobState.FAILED, "The voice broke.")
    job = runner.wait(runner.submit(JobKind.RENDER, "emma", full).id, 5)
    assert job.error.startswith("The disk is full.")


def test_bugs_get_a_reference_and_do_not_stop_the_queue(
    runner: JobRunner, caplog: pytest.LogCaptureFixture
) -> None:
    def bug(_: Progress) -> None:
        raise KeyError("secret detail")

    with caplog.at_level(logging.ERROR):
        job = runner.wait(runner.submit(JobKind.RENDER, "emma", bug).id, 5)
    assert "secret detail" not in job.error
    assert job.id in job.error
    assert job.id in caplog.text
    assert "KeyError" in caplog.text
    after = runner.submit(JobKind.RENDER, "emma", lambda _: None)
    assert runner.wait(after.id, 5).state is JobState.SUCCEEDED


def test_jobs_cut_off_by_a_restart_say_so(tmp_path: Path) -> None:
    journal = tmp_path / "jobs.json"
    before = JobRunner(journal)
    running, waiting = Blocker(), Blocker()
    one = before.submit(JobKind.RENDER, "emma", running)
    two = before.submit(JobKind.EXPORT, "emma", waiting)
    done = before.submit(JobKind.EXPORT, "persuasion", lambda _: None)
    before.cancel(done.id)
    assert running.started.wait(5)
    before.close()

    after = JobRunner(journal)
    for job_id in (one.id, two.id):
        job = after.get(job_id)
        assert (job.state, job.interrupted) == (JobState.FAILED, True)
        assert "Start it again: finished work is kept." in job.error
    assert not after.get(done.id).interrupted
    again = after.submit(JobKind.RENDER, "emma", lambda _: Outcome(summary="Done."))
    assert after.wait(again.id, 5).state is JobState.SUCCEEDED
    after.close()


def test_a_crash_is_noticed_from_the_journal_alone(tmp_path: Path) -> None:
    journal = tmp_path / "jobs.json"
    crashed = JobRunner(journal)
    work = Blocker()
    job = crashed.submit(JobKind.RENDER, "emma", work)
    assert work.started.wait(5)
    left_behind = journal.read_bytes()  # What a power cut would leave.
    crashed.close()
    journal.write_bytes(left_behind)
    after = JobRunner(journal)
    assert after.get(job.id).interrupted
    after.close()


def test_a_second_server_on_the_same_data_is_refused(runner: JobRunner, tmp_path: Path) -> None:
    with pytest.raises(BusyError, match="already running"):
        JobRunner(tmp_path / "jobs.json")


def test_only_recent_jobs_are_remembered(runner: JobRunner, tmp_path: Path) -> None:
    for number in range(60):
        last = runner.submit(JobKind.EXPORT, f"book-{number}", lambda _: None)
    runner.wait(last.id, 20)
    assert [job.subject for job in runner.all()][:2] == ["book-59", "book-58"]
    assert len(runner.all()) == 50
    assert (tmp_path / "jobs.json").read_text().count('"id"') == 50


def test_a_quiet_machine_is_cleared_up_but_a_busy_one_is_not(tmp_path: Path) -> None:
    quiet = threading.Event()
    runner = JobRunner(tmp_path / "jobs.json", on_quiet=quiet.set, quiet_after_s=0.05)
    work = Blocker()
    job = runner.submit(JobKind.RENDER, "emma", work)
    assert work.started.wait(5)
    quiet.clear()
    assert not quiet.wait(0.3)
    work.go_on.set()
    runner.wait(job.id, 5)
    assert quiet.wait(5)
    runner.close()


def test_a_waiting_job_says_for_what(runner: JobRunner) -> None:
    first = Blocker()
    runner.submit(JobKind.RENDER, "emma", first)
    second = runner.submit(JobKind.EXPORT, "persuasion", lambda _: None)
    assert second.message == "Waits until recording “emma” is finished."
    first.go_on.set()


def test_unknown_jobs(runner: JobRunner) -> None:
    with pytest.raises(NotFoundError):
        runner.get("nope")
    with pytest.raises(NotFoundError):
        runner.cancel("nope")
