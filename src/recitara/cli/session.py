"""What every command shares: output, the studio, the service, and how failures end."""

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from enum import IntEnum
from pathlib import Path
from typing import TYPE_CHECKING, Any

import typer
from pydantic import BaseModel, TypeAdapter
from rich.console import Console
from typer.core import TyperGroup

from recitara.contract.errors import BugError, explain
from recitara.paths import logs_dir
from recitara.ports import RecitaraError

if TYPE_CHECKING:  # Slow to import, and few commands need both.
    from recitara.client import Client
    from recitara.project.studio import Studio


class Exit(IntEnum):
    """What the exit status tells a script."""

    OK = 0
    FAILED = 1
    USAGE = 2
    CHECKS_FAILED = 3
    """Everything was done, but some lines did not pass the check."""
    BUG = 70
    INTERRUPTED = 130


def _console(*, stderr: bool = False) -> Console:
    # Text from books is full of [brackets] and :colons:, none of which is formatting.
    return Console(stderr=stderr, markup=False, highlight=False, emoji=False)


def _make_studio() -> "Studio":
    from recitara.project.studio import Studio

    return Studio()


def _reach_service(start: bool) -> "Client":
    from recitara.client import connect

    return connect(start=start)


@dataclass
class Session:
    """One run of the program. Tests pass their own ``make_studio`` and ``reach_service``."""

    make_studio: Callable[[], "Studio"] = _make_studio
    reach_service: Callable[[bool], "Client"] = _reach_service
    debug: bool = False
    out: Console = field(default_factory=_console)
    err: Console = field(default_factory=lambda: _console(stderr=True))
    _studio: "Studio | None" = None
    _client: "Client | None" = None

    @property
    def studio(self) -> "Studio":
        """The studio, for reading and editing projects right here.

        Files are locked and replaced as a whole, so this is safe next to a running service.
        Whatever computes for long, or loads a speech model, belongs to the ``client``.
        """
        if self._studio is None:
            self._studio = self.make_studio()
        return self._studio

    @property
    def client(self) -> "Client":
        """The background service, which is started if it is not running."""
        if self._client is None:
            with self.err.status("Starting the background service …"):
                self._client = self.reach_service(True)
        return self._client

    def running_service(self) -> "Client | None":
        """Return the background service if it is running, without starting it."""
        from recitara.client import ServiceGoneError

        try:
            self._client = self.reach_service(False)
        except ServiceGoneError:
            return None
        return self._client

    def note(self, text: str) -> None:
        """Tell the person something that is not the result; it goes to standard error."""
        self.err.print(text, style="dim", soft_wrap=True)

    def warn(self, texts: Sequence[str]) -> None:
        """Show warnings on standard error."""
        for text in texts:
            self.err.print(f"Note: {text}", style="yellow", soft_wrap=True)

    def print_json(self, value: BaseModel | Sequence[BaseModel] | dict[str, object]) -> None:
        """Print a result for programs. Plain, so that it can be piped anywhere."""
        plain = TypeAdapter(object).dump_python(value, mode="json")
        typer.echo(json.dumps(plain, indent=2, ensure_ascii=False))

    def close(self) -> None:
        """Release whatever the command used."""
        if self._studio is not None:
            self._studio.close()
        if self._client is not None:
            self._client.close()


def session(ctx: typer.Context) -> Session:
    """Return the session of the running command."""
    found = ctx.find_object(Session)
    if found is None:
        raise RuntimeError("the command was not started through the main group")
    return found


class PoliteGroup(TyperGroup):
    """Ends every failure with one line and a meaningful status instead of a traceback."""

    def invoke(self, ctx: Any) -> object:  # Typer hides the type it means.
        """Run the command."""
        run = ctx.ensure_object(Session)
        try:
            return super().invoke(ctx)
        except KeyboardInterrupt:
            run.err.print("\nStopped. Run the same command again to go on.")
            raise typer.Exit(Exit.INTERRUPTED) from None
        except Exception as error:
            # Typer's own exceptions carry a status: a wrong option, or a chosen exit.
            if run.debug or isinstance(error, typer.Abort) or hasattr(error, "exit_code"):
                raise
            message = explain(error)
            if isinstance(error, BugError):
                told = f"{message} It is {logs_dir() / 'recitara.log'}."
            elif message is None:
                told = (
                    f"Something went wrong inside Recitara ({type(error).__name__}: {error}). "
                    "Run it again with `recitara --debug …` for details."
                )
            else:
                run.err.print(f"Error: {message}", style="red", soft_wrap=True)
                raise typer.Exit(Exit.FAILED) from error
            run.err.print(told, style="red", soft_wrap=True)
            raise typer.Exit(Exit.BUG) from error
        finally:
            run.close()


class ShowGroup(TyperGroup):
    """Lets people leave out ``show``: ``recitara book emma`` means ``recitara book show emma``."""

    def parse_args(self, ctx: Any, args: list[str]) -> list[str]:
        """Put in what was left out."""
        if args and not args[0].startswith("-") and args[0] not in self.commands:
            args = ["show", *args]
        return super().parse_args(ctx, args)


def chapter_numbers(text: str | None) -> list[int] | None:
    """Turn '1-3,7' as people write it into indexes counted from 0."""
    if text is None:
        return None
    chosen: set[int] = set()
    for part in text.split(","):
        first, dash, last = part.strip().partition("-")
        try:
            start, end = int(first), int(last if dash else first)
        except ValueError:
            start, end = 0, 0
        if not 1 <= start <= end:
            raise typer.BadParameter(f"“{text}” is not a list of chapters. Write 3 or 1-3,7.")
        chosen.update(range(start - 1, end))
    return sorted(chosen)


def model_choice(text: str | None) -> tuple[str, str]:
    """Split 'ollama:qwen3:8b' into provider and model. The model may be left out."""
    provider, _, model = (text or "").partition(":")
    return provider.strip(), model.strip()


def existing_folder(path: Path | None) -> Path | None:
    """Create the output folder early, so that a typo or a full disk shows at once."""
    if path is not None:
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise RecitaraError(f"The folder {path} cannot be used: {error.strerror}.") from error
    return path
