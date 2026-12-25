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
from recitara.contract.downloads import listed, megabytes
from recitara.contract.errors import explain
from recitara.contract.services import NO_MODEL
from recitara.domain.base import Model
from recitara.extras import install_command
from recitara.internet import how_to_go_online, is_offline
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
        f"{e.info.name} ({megabytes(e.info.download_mb)} from {listed(e.info.hosts)})"
        for e in engines
        if e.status.fetched_when_needed
    ]
    told = [f"ready: {', '.join(ready)}."] if ready else []
    if coming:
        told.append(
            f"Installed, but voices not downloaded yet: {', '.join(coming)}. "
            "The first recording does that, or: recitara download NAME"
        )
    if told:
        return Health.OK, " ".join(told)
    return Health.PROBLEM, "No speech engine is ready. See: recitara engines"


def _recogniser(studio: "Studio") -> Verdict:
    model = studio.services.listening_model()
    if model is not None and not model.here:
        told = f"installed, model not downloaded yet ({model.amount})"
        if is_offline():
            return Health.ADVICE, f"{told}. Until then recordings are not compared with the text."
        return Health.OK, f"{told}; the first recording does it, or: recitara download listening"
    if name := studio.services.recogniser_name():
        return Health.OK, f"ready: {name}"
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
    where = studio.services.model_host(config.llm_provider)
    answers = f"{config.llm_provider} answers{f' ({where})' if where else ''}"
    if config.llm_model and models and config.llm_model not in models:
        return Health.ADVICE, f"{answers}, but has no {config.llm_model}."
    return Health.OK, answers


def _internet(_: "Studio") -> Verdict:
    if is_offline():
        return Health.ADVICE, f"Recitara is set to stay offline. {how_to_go_online()}"
    return Health.OK, "used only for what you start; to forbid it: recitara config set offline on"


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
    "Internet": _internet,
    "Disk": _disk,
    "Projects": _projects,
}
