"""Progress on the terminal: a bar for people, plain lines for log files."""

import time
from collections.abc import Iterator
from contextlib import contextmanager

from rich.console import Console
from rich.progress import (
    BarColumn,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
)
from rich.progress import Progress as Bars

from recitara.ports import Progress
from recitara.project.by_hand import Mailbox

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
def showing_progress(console: Console) -> Iterator[Progress]:
    """Show what a long use case reports while the block runs."""
    if not console.is_terminal:
        yield _Lines(console)
        return
    columns = (
        SpinnerColumn(),
        TextColumn("{task.description}", markup=False),
        BarColumn(bar_width=24),
        TaskProgressColumn(),
        TimeElapsedColumn(),
        TextColumn("{task.fields[message]}", style="dim", markup=False),
    )
    with Bars(*columns, console=console, transient=True) as bars:
        yield _Bar(bars)


class _Bar:
    def __init__(self, bars: Bars) -> None:
        self._bars = bars
        self._stage = ""
        self._task = bars.add_task("Starting", total=None, message="")
        self._mailbox: Mailbox | None = None
        self._asked = 0

    def asks_through(self, mailbox: Mailbox) -> None:
        self._mailbox = mailbox

    def update(self, stage: str, done: int, total: int, message: str = "") -> None:
        question = self._mailbox.pending() if self._mailbox else None
        if question and question.number != self._asked:
            # Too important for the end of a line that the window may cut off.
            self._asked = question.number
            self._bars.console.print(message, soft_wrap=True)
        if stage != self._stage:
            self._stage = stage
            self._bars.reset(self._task, description=_title(stage))
        self._bars.update(self._task, completed=done, total=total or None, message=message)


class _Lines:
    """One line when something new begins, and a sign of life now and then."""

    def __init__(self, console: Console) -> None:
        self._console = console
        self._shown = ("", "")
        self._last = 0.0

    def update(self, stage: str, done: int, total: int, message: str = "") -> None:
        topic = (stage, message.rpartition(" · ")[0] or message)
        now = time.monotonic()
        if topic == self._shown or (stage == self._shown[0] and now - self._last < _LINE_EVERY_S):
            return
        self._shown, self._last = topic, now
        share = f"{100 * done // total:3} %  " if total else ""
        self._console.print(f"{share}{_title(stage)}  {message}".rstrip())


def _title(stage: str) -> str:
    return _TITLES.get(stage, stage.replace("_", " ").capitalize())
