"""``recitara doctor``: is everything in place, and if not, what to do."""

import typer
from rich.table import Table
from rich.text import Text

from recitara.cli.options import JsonOption
from recitara.cli.session import Exit, session
from recitara.contract.checkup import Condition, Finding, Part
from recitara.domain.base import Model

_NAMES = {
    Part.FFMPEG: "ffmpeg",
    Part.ENGINES: "Speech engine",
    Part.LISTENING: "Recogniser",
    Part.READER: "Language model",
    Part.INTERNET: "Internet",
    Part.DISK: "Disk",
    Part.BOOKS: "Projects",
}
_COLOURS = {Condition.OK: "green", Condition.ADVICE: "yellow", Condition.PROBLEM: "red"}


class _Line(Model):
    """A finding as this command prints it."""

    part: str
    health: Condition
    detail: str


def doctor(ctx: typer.Context, as_json: JsonOption = False) -> None:
    """Check whether everything needed is in place, and say what to do if not.

    If a language model on the internet is chosen for new books, it is asked whether it answers.
    """
    run = session(ctx)
    # Whoever calls the doctor wants to know, so the language model is asked wherever it is.
    findings = run.studio.checkup.examine(ask=True)
    if as_json:
        run.print_json([_as_line(finding) for finding in findings])
    else:
        table = Table(box=None, pad_edge=False, show_header=False)
        for finding in findings:
            line = _as_line(finding)
            health = Text(line.health.value, style=_COLOURS[line.health])
            table.add_row(line.part, health, line.detail)
        run.out.print(table)
    if any(finding.condition is Condition.PROBLEM for finding in findings):
        raise typer.Exit(Exit.FAILED)


def _as_line(finding: Finding) -> _Line:
    return _Line(
        part=_NAMES[finding.part],
        health=finding.condition,
        detail=f"{finding.detail} {finding.remedy}".rstrip(),
    )
