"""One job after the other, visible, stoppable, honest about failures."""

import errno
import logging
import os
import random
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from recitara.contract.errors import BusyError, NotFoundError
from recitara.contract.jobs import JobKind, JobState
from recitara.contract.outcomes import Outcome
from recitara.ports import Progress, RecitaraError
from recitara.project.by_hand import Asker, Mailbox
from recitara.project.jobs import JobRunner
from recitara.project.progress import Stepper
from recitara.project.waiting import Lane, NeedsTheMachineError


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
    assert first.started.wait(60)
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
    assert work.started.wait(60)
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
    assert first.started.wait(60)
    one = runner.submit(JobKind.RENDER, "emma", lambda _: None, request="all")
    again = runner.submit(JobKind.RENDER, "emma", lambda _: None, request="all")
    other = runner.submit(JobKind.RENDER, "emma", lambda _: None, request="chapter 1")
    assert one.id == again.id != other.id
    first.go_on.set()


def test_making_a_book_that_is_being_made_returns_the_running_job(runner: JobRunner) -> None:
    work, never = Blocker(), Blocker()
    running = runner.submit(JobKind.MAKE, "emma", work, request="all")
    assert work.started.wait(60)
    again = runner.submit(JobKind.MAKE, "emma", never, request="all")
    assert (again.id, again.state) == (running.id, JobState.RUNNING)
    other = runner.submit(JobKind.MAKE, "emma", lambda _: None, request="chapter 1")
    assert other.id != running.id
    work.go_on.set()
    assert runner.wait(other.id, 5).state is JobState.SUCCEEDED
    assert not never.started.is_set()


def test_a_book_can_be_made_anew_while_the_job_before_is_stopping(runner: JobRunner) -> None:
    work = Blocker()
    stopped = runner.submit(JobKind.MAKE, "emma", work)
    assert work.started.wait(60)
    with runner._changed:  # The running job cannot react before we have asked again.
        runner.cancel(stopped.id)
        again = runner.submit(JobKind.MAKE, "emma", lambda _: None)
    assert again.id != stopped.id
    assert runner.wait(again.id, 5).state is JobState.SUCCEEDED


def test_a_running_recording_does_not_stand_in_for_a_later_one(runner: JobRunner) -> None:
    work = Blocker()
    running = runner.submit(JobKind.RENDER, "emma", work)
    assert work.started.wait(60)
    assert runner.submit(JobKind.RENDER, "emma", lambda _: None).id != running.id
    work.go_on.set()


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
    assert running.started.wait(60)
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
    assert work.started.wait(60)
    left_behind = journal.read_bytes()  # What a power cut would leave.
    crashed.close()
    journal.write_bytes(left_behind)
    after = JobRunner(journal)
    assert after.get(job.id).interrupted
    after.close()


def test_a_full_disk_does_not_end_the_queue(runner: JobRunner, tmp_path: Path, monkeypatch) -> None:
    def full(*_: object) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")

    with monkeypatch.context() as disk:
        disk.setattr("recitara.project.jobs.write_journal", full)
        for book in ("emma", "persuasion"):
            job = runner.submit(JobKind.RENDER, book, lambda _: Outcome(summary="Done."))
            assert runner.wait(job.id, 5).state is JobState.SUCCEEDED
    # With room again, nothing is missing from the list.
    runner.submit(JobKind.RENDER, "sanditon", lambda _: None)
    written = (tmp_path / "jobs.json").read_text()
    assert all(book in written for book in ("emma", "persuasion", "sanditon"))


def test_work_that_ends_too_late_leaves_the_list_of_the_successor_alone(tmp_path: Path) -> None:
    started, go_on = threading.Event(), threading.Event()

    def deaf(_: Progress) -> None:
        started.set()
        go_on.wait(60)

    journal = tmp_path / "jobs.json"
    before = JobRunner(journal)
    job = before.submit(JobKind.RENDER, "emma", deaf)
    assert started.wait(60)
    before.close(timeout_s=0.01)
    after = JobRunner(journal)
    done = after.submit(JobKind.EXPORT, "persuasion", lambda _: None)
    after.wait(done.id, 5)
    go_on.set()
    for worker in before._workers:
        worker.join(60)
    assert done.id in journal.read_text()
    assert after.get(job.id).interrupted
    after.close()


def test_a_second_service_on_the_same_data_is_refused(runner: JobRunner, tmp_path: Path) -> None:
    with pytest.raises(BusyError, match="another process"):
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
    assert work.started.wait(60)
    quiet.clear()
    assert not quiet.wait(0.3)
    work.go_on.set()
    runner.wait(job.id, 5)
    assert quiet.wait(60)
    runner.close()


def test_a_waiting_job_says_for_what(runner: JobRunner) -> None:
    first = Blocker()
    runner.submit(JobKind.RENDER, "emma", first)
    second = runner.submit(JobKind.EXPORT, "persuasion", lambda _: None)
    assert second.message == "Waits until recording “emma” is finished."
    first.go_on.set()


def test_a_job_by_hand_queues_for_the_machine_once_it_needs_it(runner: JobRunner) -> None:
    order: list[str] = []

    def making(progress: _Stepping) -> Outcome:
        progress.begins(JobKind.ANALYSE, 1, 3)
        order.append("read")
        progress.begins(JobKind.RENDER, 2, 3)
        order.append("record")
        progress.begins(JobKind.EXPORT, 3, 3)
        return Outcome(summary="Made.")

    busy = Blocker()
    first = runner.submit(JobKind.RENDER, "emma", busy)
    assert busy.started.wait(60)
    made = runner.submit(JobKind.MAKE, "persuasion", making, lane=Lane.PERSON)
    _until(lambda: "emma" in runner.get(made.id).message)
    assert order == ["read"]
    assert runner.get(made.id).message == "Waits until recording “emma” is finished."
    last = runner.submit(JobKind.RENDER, "sanditon", lambda _: order.append("sanditon"))
    busy.go_on.set()
    assert runner.wait(last.id, 5).state is JobState.SUCCEEDED
    assert order == ["read", "record", "sanditon"]
    step = runner.get(made.id).step
    assert (step.number, step.of) == (3, 3)
    assert runner.get(first.id).state is JobState.SUCCEEDED


def test_files_are_written_beside_the_recording_of_another_book(runner: JobRunner) -> None:
    recording = Blocker()
    long = runner.submit(JobKind.RENDER, "emma", recording)
    assert recording.started.wait(60)
    files = runner.submit(JobKind.EXPORT, "persuasion", lambda _: None, lane=Lane.MOMENT)
    assert files.message == ""
    assert runner.wait(files.id, 5).state is JobState.SUCCEEDED
    assert runner.get(long.id).state is JobState.RUNNING
    recording.go_on.set()


def test_the_files_of_a_book_wait_for_its_own_recording_but_hold_up_nobody(
    runner: JobRunner,
) -> None:
    recording = Blocker()
    runner.submit(JobKind.RENDER, "emma", recording)
    assert recording.started.wait(60)
    own = runner.submit(JobKind.EXPORT, "emma", lambda _: None, lane=Lane.MOMENT)
    assert own.message == "Waits until recording “emma” is finished."
    other = runner.submit(JobKind.EXPORT, "persuasion", lambda _: None, lane=Lane.MOMENT)
    assert runner.wait(other.id, 5).state is JobState.SUCCEEDED
    assert runner.get(own.id).state is JobState.QUEUED
    recording.go_on.set()
    assert runner.wait(own.id, 5).state is JobState.SUCCEEDED


def test_a_recording_keeps_its_place_while_the_files_of_its_book_are_written(
    runner: JobRunner,
) -> None:
    order: list[str] = []
    writing, before = Blocker(), Blocker()
    runner.submit(JobKind.RENDER, "sanditon", before)
    assert before.started.wait(60)
    runner.submit(JobKind.EXPORT, "emma", writing, lane=Lane.MOMENT)
    assert writing.started.wait(60)
    emma = runner.submit(JobKind.RENDER, "emma", lambda _: order.append("emma"))
    last = runner.submit(JobKind.RENDER, "persuasion", lambda _: order.append("persuasion"))
    before.go_on.set()
    time.sleep(0.1)
    assert runner.get(emma.id).state is runner.get(last.id).state is JobState.QUEUED
    writing.go_on.set()
    assert runner.wait(last.id, 5).state is JobState.SUCCEEDED
    assert order == ["emma", "persuasion"]


def test_a_book_that_is_read_by_hand_is_overtaken(runner: JobRunner) -> None:
    person = Blocker()
    runner.submit(JobKind.ANALYSE, "emma", person, lane=Lane.PERSON)
    assert person.started.wait(60)
    emma = runner.submit(JobKind.RENDER, "emma", lambda _: None)
    assert emma.message == "Waits until the questions about “emma” are answered."
    other = runner.submit(JobKind.RENDER, "persuasion", lambda _: None)
    assert runner.wait(other.id, 5).state is JobState.SUCCEEDED
    assert runner.get(emma.id).state is JobState.QUEUED
    person.go_on.set()
    assert runner.wait(emma.id, 5).state is JobState.SUCCEEDED


def test_a_book_and_an_engine_of_the_same_name_do_not_wait_for_each_other(
    runner: JobRunner,
) -> None:
    installing = Blocker()
    runner.submit(JobKind.INSTALL_ENGINE, "piper", installing)
    assert installing.started.wait(60)
    files = runner.submit(JobKind.EXPORT, "piper", lambda _: None, lane=Lane.MOMENT)
    assert runner.wait(files.id, 5).state is JobState.SUCCEEDED
    installing.go_on.set()


def test_short_work_that_needs_the_machine_after_all_queues_for_it(runner: JobRunner) -> None:
    begun: list[JobKind] = []

    def making(progress: _Stepping) -> Outcome:
        for number, kind in enumerate((JobKind.RENDER, JobKind.EXPORT), 1):
            progress.begins(kind, number, 2)
            begun.append(kind)
        return Outcome(summary="Made.")

    busy = Blocker()
    runner.submit(JobKind.RENDER, "emma", busy)
    assert busy.started.wait(60)
    made = runner.submit(JobKind.MAKE, "persuasion", making, lane=Lane.MOMENT)
    _until(lambda: "emma" in runner.get(made.id).message)
    waiting = runner.get(made.id)
    assert (waiting.state, waiting.started_at, begun) == (JobState.QUEUED, None, [])
    # The lane is free again for others, and asking again finds the job where it is now.
    files = runner.submit(JobKind.EXPORT, "sanditon", lambda _: None, lane=Lane.MOMENT)
    assert runner.wait(files.id, 5).state is JobState.SUCCEEDED
    assert runner.submit(JobKind.MAKE, "persuasion", making, lane=Lane.MOMENT).id == made.id
    busy.go_on.set()
    assert runner.wait(made.id, 5).state is JobState.SUCCEEDED
    assert begun == [JobKind.RENDER, JobKind.EXPORT]


def test_short_work_can_be_stopped_after_it_moved(runner: JobRunner) -> None:
    def moves(_: Progress) -> None:
        raise NeedsTheMachineError

    busy = Blocker()
    runner.submit(JobKind.RENDER, "emma", busy)
    assert busy.started.wait(60)
    moved = runner.submit(JobKind.MAKE, "persuasion", moves, lane=Lane.MOMENT)
    _until(lambda: "emma" in runner.get(moved.id).message)
    assert runner.cancel(moved.id).state is JobState.CANCELLED
    busy.go_on.set()


@pytest.mark.parametrize("seed", range(5))
def test_no_book_is_ever_worked_on_twice_at_once(runner: JobRunner, seed: int) -> None:
    chance = random.Random(seed)
    all_are_waiting = threading.Event()
    at_work: list[str] = []
    clashes: list[str] = []
    order: dict[str, list[int]] = {}

    def work_on(book: str, number: int) -> Callable[[Progress], None]:
        def work(_: Progress) -> None:
            if book in at_work:
                clashes.append(book)
            at_work.append(book)
            all_are_waiting.wait(60)
            time.sleep(0.002)
            order.setdefault(book, []).append(number)
            at_work.remove(book)

        return work

    jobs = []
    books, lanes = ("emma", "persuasion", "sanditon"), tuple(Lane)
    # One of each to begin with, then as it comes.
    wanted = [*zip(books, lanes, strict=True)]
    wanted += [(chance.choice(books), chance.choice(lanes)) for _ in range(42)]
    for number, (book, lane) in enumerate(wanted):
        kind = JobKind.EXPORT if lane is Lane.MOMENT else JobKind.RENDER
        jobs.append(
            runner.submit(kind, book, work_on(book, number), request=str(number), lane=lane)
        )
    _until(lambda: len(at_work) == len(lanes))  # Different books do go on side by side.
    all_are_waiting.set()
    for job in jobs:
        assert runner.wait(job.id, 60).state is JobState.SUCCEEDED
    assert clashes == []
    assert all(numbers == sorted(numbers) for numbers in order.values())
    assert sum(map(len, order.values())) == len(jobs)


def test_a_question_nobody_answered_last_time_is_not_asked_for_another_book(
    runner: JobRunner, tmp_path: Path
) -> None:
    page = tmp_path / "0001-abc.prompt.md"
    page.write_text("Who speaks in Emma?")
    os.utime(page, ns=(1, 1))
    watching, asked, go_on = (threading.Event() for _ in range(3))

    def ask(progress: Progress) -> None:
        assert isinstance(progress, Asker)
        progress.asks_through(Mailbox(str(tmp_path)))
        watching.set()
        asked.wait(60)
        page.touch()  # As a model does that asks the same again.
        go_on.wait(60)

    job = runner.submit(JobKind.ANALYSE, "persuasion", ask, lane=Lane.PERSON)
    assert watching.wait(60)
    assert runner.get(job.id).question is None
    asked.set()
    while (question := runner.get(job.id).question) is None:
        time.sleep(0.01)
    assert question.text == "Who speaks in Emma?"
    go_on.set()


def test_a_job_by_hand_can_be_stopped_while_it_queues(runner: JobRunner) -> None:
    busy = Blocker()
    runner.submit(JobKind.RENDER, "emma", busy)
    assert busy.started.wait(60)
    made = runner.submit(
        JobKind.MAKE, "persuasion", lambda p: p.begins(JobKind.RENDER, 1, 2), lane=Lane.PERSON
    )
    _until(lambda: "emma" in runner.get(made.id).message)
    runner.cancel(made.id)
    assert runner.wait(made.id, 5).state is JobState.CANCELLED
    busy.go_on.set()
    last = runner.submit(JobKind.EXPORT, "emma", lambda _: None)
    assert runner.wait(last.id, 5).state is JobState.SUCCEEDED


class _Stepping(Progress, Stepper): ...


def _until(happened: Callable[[], object]) -> None:
    for _ in range(500):
        if happened():
            return
        time.sleep(0.01)
    raise AssertionError("it never happened")


def test_unknown_jobs(runner: JobRunner) -> None:
    with pytest.raises(NotFoundError):
        runner.get("nope")
    with pytest.raises(NotFoundError):
        runner.cancel("nope")
