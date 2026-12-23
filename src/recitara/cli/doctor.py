"""``recitara doctor``: is everything in place, and if not, what to do."""

import shutil
from collections.abc import Callable
from enum import StrEnum
from typing import TYPE_CHECKING

import typer
from rich.table import Table
from rich.text import Text

from recitara.cli.options import JsonOption
from recitara.cli.session import Exit, session
from recitara.contract.errors import explain
from recitara.contract.services import NO_MODEL
from recitara.domain.base import Model
from recitara.extras import install_command
from recitara.paths import home_dir
from recitara.project import ffmpeg

if TYPE_CHECKING:
    from recitara.project.studio import Studio

_ROOMY_GB = 5


class Health(StrEnum):
    """How a part is doing."""

    OK = "ok"
    ADVICE = "advice"
    """Works, but not as well as it could."""
    PROBLEM = "problem"
    """Making an audiobook will fail."""


class Finding(Model):
    """One line of the examination."""

    part: str
    health: Health
    detail: str


def doctor(ctx: typer.Context, as_json: JsonOption = False) -> None:
    """Check whether everything needed is in place, and say what to do if not."""
    run = session(ctx)
    findings = [_safely(part, check, run.studio) for part, check in _CHECKS.items()]
    if as_json:
        run.print_json(findings)
    else:
        colours = {Health.OK: "green", Health.ADVICE: "yellow", Health.PROBLEM: "red"}
        table = Table(box=None, pad_edge=False, show_header=False)
        for finding in findings:
            health = Text(finding.health.value, style=colours[finding.health])
            table.add_row(finding.part, health, finding.detail)
        run.out.print(table)
    if any(finding.health is Health.PROBLEM for finding in findings):
        raise typer.Exit(Exit.FAILED)


Verdict = tuple[Health, str]


def _safely(part: str, check: Callable[["Studio"], Verdict], studio: "Studio") -> Finding:
    """Run a check so that one failing part does not hide the others."""
    try:
        health, detail = check(studio)
    except Exception as error:
        message = explain(error) or f"{type(error).__name__}: {error}"
        health, detail = Health.PROBLEM, message
    return Finding(part=part, health=health, detail=detail)


def _ffmpeg(_: "Studio") -> Verdict:
    advice = ffmpeg.missing()
    return (Health.PROBLEM, advice) if advice else (Health.OK, "found")


def _engines(studio: "Studio") -> Verdict:
    engines = studio.services.engines()
    ready = [e.info.name for e in engines if e.status.available]
    coming = [
        f"{e.info.name} (the first recording downloads {e.info.download_mb} MB)"
        for e in engines
        if e.status.fetched_when_needed
    ]
    if ready or coming:
        return Health.OK, f"ready: {', '.join([*coming, *ready])}"
    return Health.PROBLEM, "No speech engine is ready. See: recitara engines"


def _recogniser(studio: "Studio") -> Verdict:
    name = studio.services.recogniser_name()
    if name:
        return Health.OK, name
    return (
        Health.ADVICE,
        "None installed, so recordings are not compared with the text. "
        f"Install one with: {install_command('asr')}",
    )


def _language_model(studio: "Studio") -> Verdict:
    config = studio.services.config()
    if config.llm_provider == NO_MODEL:
        return (
            Health.ADVICE,
            "None chosen, so characters are found by simple rules. "
            "Choose one with: recitara config set llm_provider ollama",
        )
    models = studio.services.models(config.llm_provider)
    if config.llm_model and models and config.llm_model not in models:
        return Health.ADVICE, f"{config.llm_provider} answers, but has no {config.llm_model}."
    return Health.OK, f"{config.llm_provider} answers"


def _disk(studio: "Studio") -> Verdict:
    folder = home_dir()
    existing = next(p for p in (folder, *folder.parents) if p.exists())
    free = shutil.disk_usage(existing).free / 1e9
    detail = f"{free:.0f} GB free in {folder}"
    if free < _ROOMY_GB:
        return Health.ADVICE, f"{detail}. Models and lossless audio may need more."
    return Health.OK, detail


def _projects(studio: "Studio") -> Verdict:
    found = studio.details.all()
    broken = [project.id for project in found if project.problem]
    if broken:
        return Health.ADVICE, f"cannot be read: {', '.join(broken)}"
    return Health.OK, f"{len(found)} found"


_CHECKS: dict[str, Callable[["Studio"], Verdict]] = {
    "ffmpeg": _ffmpeg,
    "Speech engine": _engines,
    "Recogniser": _recogniser,
    "Language model": _language_model,
    "Disk": _disk,
    "Projects": _projects,
}
