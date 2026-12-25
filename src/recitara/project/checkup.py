"""Looks whether everything is in place, and says what to do if not."""

import shutil
from collections.abc import Callable
from typing import NamedTuple

from recitara.contract.checkup import Condition, Finding, Part
from recitara.contract.downloads import megabytes
from recitara.contract.errors import explain
from recitara.contract.services import NO_MODEL
from recitara.contract.wording.format import join
from recitara.extras import install_command
from recitara.internet import how_to_go_online, is_offline
from recitara.paths import home_dir
from recitara.project import ffmpeg
from recitara.project.details import Details
from recitara.project.services import Services

_ROOMY_GB = 5


class _Verdict(NamedTuple):
    condition: Condition
    detail: str
    remedy: str = ""
    not_asked: str = ""


class Checkup:
    """The use case behind ``recitara doctor`` and the page of the window that shows the same."""

    def __init__(self, services: Services, details: Details) -> None:
        self._services = services
        self._details = details

    def examine(self, *, ask: bool = False) -> list[Finding]:
        """Look at every part.

        ``ask`` allows to contact a language model on the internet. One on this computer is asked
        in any case.
        """
        checks: dict[Part, Callable[[], _Verdict]] = {
            Part.FFMPEG: self._ffmpeg,
            Part.ENGINES: self._engines,
            Part.LISTENING: self._listening,
            Part.READER: lambda: self._reader(ask=ask),
            Part.INTERNET: self._internet,
            Part.DISK: self._disk,
            Part.BOOKS: self._books,
        }
        return [_safely(part, check) for part, check in checks.items()]

    def _ffmpeg(self) -> _Verdict:
        if advice := ffmpeg.missing():
            return _Verdict(Condition.PROBLEM, advice)
        return _Verdict(Condition.OK, "found")

    def _engines(self) -> _Verdict:
        engines = self._services.engines()
        ready = [e.info.name for e in engines if e.status.available]
        coming = [
            f"{e.info.name} ({megabytes(e.info.download_mb)} from {join(e.info.hosts)})"
            for e in engines
            if e.status.fetched_when_needed
        ]
        told = [f"ready: {', '.join(ready)}."] if ready else []
        if not coming:
            if told:
                return _Verdict(Condition.OK, told[0])
            return _Verdict(
                Condition.PROBLEM, "No speech engine is ready.", "See: recitara engines"
            )
        told.append(
            f"Installed, but voices not downloaded yet: {', '.join(coming)}. The first recording "
            "does that."
        )
        return _Verdict(Condition.OK, " ".join(told), "Or now: recitara download NAME")

    def _listening(self) -> _Verdict:
        model = self._services.listening_model()
        if model is not None and not model.here:
            told = f"installed, model not downloaded yet ({model.amount})"
            if is_offline():
                return _Verdict(
                    Condition.ADVICE,
                    f"{told}. Until then recordings are not compared with the text.",
                )
            return _Verdict(
                Condition.OK,
                f"{told}. The first recording does it.",
                "Or now: recitara download listening",
            )
        if name := self._services.recogniser_name():
            return _Verdict(Condition.OK, f"ready: {name}")
        return _Verdict(
            Condition.ADVICE,
            "None installed, so recordings are not compared with the text.",
            f"Install one with: {install_command('asr')}",
        )

    def _reader(self, *, ask: bool) -> _Verdict:
        config = self._services.config()
        provider = config.llm_provider
        if provider == NO_MODEL:
            return _Verdict(
                Condition.ADVICE,
                "None chosen, so characters are found by simple rules.",
                "Choose one with: recitara config set llm_provider ollama",
            )
        name = next((p.name for p in self._services.providers() if p.id == provider), provider)
        host = self._services.model_host(provider)
        # Set to stay offline, asking is refused before anybody is contacted, and says so.
        if host and not ask and not is_offline():
            return _Verdict(
                Condition.OK,
                f"{name} is chosen. It is on the internet and has not been asked.",
                not_asked=host,
            )
        models = self._services.models(provider)
        answers = f"{name} answers{f' ({host})' if host else ''}"
        if config.llm_model and models and config.llm_model not in models:
            return _Verdict(Condition.ADVICE, f"{answers}, but has no {config.llm_model}.")
        return _Verdict(Condition.OK, answers)

    def _internet(self) -> _Verdict:
        if is_offline():
            return _Verdict(
                Condition.ADVICE, "Recitara is set to stay offline.", how_to_go_online()
            )
        return _Verdict(
            Condition.OK,
            "used only for what you start.",
            "To forbid it: recitara config set offline on",
        )

    def _disk(self) -> _Verdict:
        folder = home_dir()
        existing = next(p for p in (folder, *folder.parents) if p.exists())
        free = shutil.disk_usage(existing).free / 1e9
        detail = f"{free:.0f} GB free in {folder}"
        if free < _ROOMY_GB:
            return _Verdict(Condition.ADVICE, f"{detail}. Models and lossless audio may need more.")
        return _Verdict(Condition.OK, detail)

    def _books(self) -> _Verdict:
        found = self._details.all()
        broken = [project.id for project in found if project.problem]
        if broken:
            return _Verdict(Condition.ADVICE, f"cannot be read: {', '.join(broken)}")
        return _Verdict(Condition.OK, f"{len(found)} found")


def _safely(part: Part, check: Callable[[], _Verdict]) -> Finding:
    """Look at a part so that one that is broken does not hide the others."""
    try:
        verdict = check()
    except Exception as error:
        message = explain(error) or f"{type(error).__name__}: {error}"
        verdict = _Verdict(Condition.PROBLEM, message)
    return Finding(part=part, **verdict._asdict())
