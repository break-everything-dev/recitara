"""``recitara`` without a command, and ``recitara open``: the window."""

import os
import sys
from importlib import import_module
from importlib.util import find_spec
from typing import Annotated

import typer

from recitara.contract.errors import NotFoundError, NotReadyError
from recitara.extras import install_command
from recitara.paths import projects_dir

_INSTEAD = (
    "Everything works here, too: `recitara make BOOK` turns a book into an audiobook, and "
    "`recitara --help` lists the rest."
)


def open_window(
    project: Annotated[
        str | None, typer.Argument(help="Project id, as shown by `recitara projects`.")
    ] = None,
) -> None:
    """Open the window, at a project if one is given."""
    if project is not None and not (projects_dir() / project / "project.json").is_file():
        raise NotFoundError(f"There is no project “{project}”.")
    show_window([] if project is None else [project])


def show_window(arguments: list[str]) -> None:
    """Run the window in this process until it is closed."""
    if find_spec("PySide6") is None:
        raise NotReadyError(
            "The window needs Qt for Python, which is not installed. Install it with: "
            f"{install_command('desktop')}. {_INSTEAD}"
        )
    if not _has_display():
        raise NotReadyError(f"There is no display to open a window on. {_INSTEAD}")
    status = import_module("recitara.desktop.main").main(arguments)
    if status:
        raise typer.Exit(status)


def _has_display() -> bool:
    if sys.platform in {"win32", "darwin"}:
        return True
    return any(os.environ.get(n) for n in ("DISPLAY", "WAYLAND_DISPLAY", "QT_QPA_PLATFORM"))
