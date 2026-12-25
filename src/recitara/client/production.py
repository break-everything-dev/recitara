"""Starting long jobs, and what comes out of them."""

from collections.abc import Iterable
from pathlib import Path

from recitara.client.calls import Calls, at
from recitara.client.projects import whole
from recitara.contract.downloads import Announcement
from recitara.contract.jobs import Job, JobKind
from recitara.contract.projects import LocalFile, OutputFile, TimelineEntry
from recitara.contract.requests import (
    AcceptRequest,
    AnalyseRequest,
    ExportRequest,
    MakeRequest,
    RenderRequest,
)
from recitara.domain.report import ChapterReport
from recitara.domain.settings import OutputSettings


class ProductionCalls(Calls):
    """What a project is for."""

    def make(
        self,
        project: str,
        *,
        provider: str = "",
        model: str = "",
        chapters: Iterable[int] | None = None,
        folder: Path | str | None = None,
        force: bool = False,
    ) -> Job:
        """Start going the whole way: read, record, write the files.

        ``force`` records from scratch, also what is up to date.
        """
        request = MakeRequest(
            provider=provider,
            model=model,
            chapters=_listed(chapters),
            folder=_folder(folder),
            force=force,
        )
        return self._send("POST", Job, at("projects", project, "make"), request)

    def will_fetch(
        self,
        project: str,
        work: JobKind = JobKind.MAKE,
        *,
        provider: str = "",
        model: str = "",
        chapters: Iterable[int] | None = None,
        force: bool = False,
    ) -> Announcement:
        """Ask what making, reading or recording a book would download, before it is started."""
        params = {"work": work.value, "provider": provider, "model": model, "force": force}
        some = {} if chapters is None else {"chapters": list(chapters)}
        return self._get(Announcement, at("projects", project, "downloads"), {**params, **some})

    def analyse(
        self,
        project: str,
        *,
        provider: str = "",
        model: str = "",
        chapters: Iterable[int] | None = None,
    ) -> Job:
        """Start finding out who speaks, how, and what is heard."""
        request = AnalyseRequest(provider=provider, model=model, chapters=_listed(chapters))
        return self._send("POST", Job, at("projects", project, "analyse"), request)

    def render(
        self, project: str, *, chapters: Iterable[int] | None = None, force: bool = False
    ) -> Job:
        """Start recording what is missing or out of date."""
        request = RenderRequest(chapters=_listed(chapters), force=force)
        return self._send("POST", Job, at("projects", project, "render"), request)

    def export(
        self,
        project: str,
        *,
        output: OutputSettings | None = None,
        chapters: Iterable[int] | None = None,
        folder: Path | str | None = None,
    ) -> Job:
        """Start writing the files to take away. ``output`` becomes the project's setting."""
        request = ExportRequest(output=output, chapters=_listed(chapters), folder=_folder(folder))
        return self._send("POST", Job, at("projects", project, "export"), request)

    def report(self, project: str, chapter: int) -> ChapterReport:
        """Return what the checks found in a chapter."""
        return self._get(ChapterReport, at("projects", project, "reports", chapter))

    def accept_line(
        self, project: str, chapter: int, utterance: str, *, accepted: bool = True
    ) -> ChapterReport:
        """Note that somebody listened to a doubtful line and found it fine."""
        path = at("projects", project, "reports", chapter, "accept")
        request = AcceptRequest(utterance_id=utterance, accepted=accepted)
        return self._send("POST", ChapterReport, path, request)

    def timeline(self, project: str, chapter: int) -> list[TimelineEntry]:
        """Return when each line of a chapter is heard."""
        return self._get(list[TimelineEntry], at("projects", project, "timeline", chapter))

    def audio(self, project: str, chapter: int) -> LocalFile:
        """Say where the finished chapter is."""
        return self._get(LocalFile, at("projects", project, "audio", chapter))

    def output(self, project: str) -> list[OutputFile]:
        """List the finished files."""
        return self._get(list[OutputFile], at("projects", project, "output"))


def _listed(chapters: Iterable[int] | None) -> list[int] | None:
    return None if chapters is None else list(chapters)


def _folder(path: Path | str | None) -> str:
    return "" if path is None else whole(path)
