"""Progress on the terminal: a bar for people, plain lines for log files."""

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

from rich.console import Console
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
)

from recitara.contract.jobs import Job, JobState

Show = Callable[[Job], None]

_LINE_EVERY_S = 15.0
_TITLES = {
    "characters": "Meeting the characters",
    "download": "Downloading",
    "export": "Writing files",
    "install": "Installing",
    "read": "Reading the files",
    "render": "Recording",
    "script": "Working out who speaks",
}


@contextmanager
def showing(console: Console) -> Iterator[Show]:
    """Show the states of a job that are passed in while the block runs."""
    if not console.is_terminal:
        yield _Lines(console).show
        return
    columns = (
        SpinnerColumn(),
        TextColumn("{task.description}", markup=False),
        BarColumn(bar_width=24),
        TaskProgressColumn(),
        TimeElapsedColumn(),
        TextColumn("{task.fields[left]}", markup=False),
        TextColumn("{task.fields[message]}", style="dim", markup=False),
    )
    with Progress(*columns, console=console, transient=True) as bars:
        yield _Bar(bars).show


class _Bar:
    def __init__(self, bars: Progress) -> None:
        self._bars = bars
        self._title = ""
        self._task = bars.add_task("Starting", total=None, message="", left="")
        self._asked = _NOTHING

    def show(self, job: Job) -> None:
        if (asked := _asked(job, self._asked)) != self._asked:
            # Too important for the end of a line that the window may cut off.
            self._asked = asked
            self._bars.console.print(job.message, soft_wrap=True)
        if (title := _title(job)) != self._title:
            self._title = title
            self._bars.reset(self._task, description=title)
        self._bars.update(
            self._task,
            completed=job.done,
            total=job.total or None,
            message=job.message,
            left=time_left(job),
        )


class _Lines:
    """One line when something new begins, and a sign of life now and then."""

    def __init__(self, console: Console) -> None:
        self._console = console
        self._shown = ("", "")
        self._asked = _NOTHING
        self._last = 0.0

    def show(self, job: Job) -> None:
        if job.finished:
            return  # The result says more.
        title, message = _title(job), job.message
        topic = (title, message.rpartition(" · ")[0] or message)
        now, asked = time.monotonic(), _asked(job, self._asked)
        waits = title == self._shown[0] and now - self._last < _LINE_EVERY_S
        # A question does not wait: nothing happens until somebody has read it.
        if asked == self._asked and (topic == self._shown or waits):
            return
        self._shown, self._asked, self._last = topic, asked, now
        share = f"{job.share:4.0%}  " if job.total else ""
        self._console.print(f"{share}{title}  {message}".rstrip(), soft_wrap=True)


_Asked = tuple[int, int, str]
_NOTHING: _Asked = (0, 0, "")


def _asked(job: Job, before: _Asked) -> _Asked:
    """Tell one question from the next, and from the same one with its answer refused.

    The message may arrive a moment after the question it is about, so it counts as well.
    """
    question = job.question
    return (question.number, question.refusals, job.message) if question else before


def _title(job: Job) -> str:
    if job.state is JobState.QUEUED:
        return "Waiting"
    if not job.stage:
        return "Starting"
    return _TITLES.get(job.stage, job.stage.replace("_", " ").capitalize())


def time_left(job: Job) -> str:
    """Return an estimate in words, or nothing while there is none."""
    seconds = job.seconds_left(datetime.now(UTC))
    if seconds is None:
        return ""
    minutes = round(seconds / 60)
    if minutes < 1:
        return "less than a minute left"
    if minutes < 60:
        return f"about {minutes} min left"
    return f"about {seconds / 3600:.1f} h left".replace(".0 h", " h")
