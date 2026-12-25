"""The page where the recording is made: what will happen, and the button that makes it happen."""

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from recitara.contract.downloads import Announcement
from recitara.contract.jobs import Job, JobKind, JobState
from recitara.contract.projects import ChapterInfo
from recitara.contract.wording.format import count
from recitara.desktop.bridge.audiobook import Recording, chapter_track_id
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.book_settings import BookSettingsBridge
from recitara.desktop.bridge.choices import ChoicesBridge
from recitara.desktop.bridge.engine_choice import EngineChoice
from recitara.desktop.bridge.folders import open_folder
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.model_choice import ModelChoice
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.partly import PartlyBridge
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.bridge.rows import Rows
from recitara.desktop.bridge.studio import StudioBridge
from recitara.desktop.model.making import (
    Need,
    Plan,
    button,
    chapter_state,
    doubts,
    fetched_first,
    fetched_in_short,
    plan_of,
    single_steps,
    summary,
    way,
)
from recitara.domain.settings import ProductionSettings
from recitara.ports import RecitaraError

if TYPE_CHECKING:
    from recitara.client import Client

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1

_STOPPED = {
    JobKind.ANALYSE: "The last reading stopped",
    JobKind.EXPORT: "The files were not written",
}


@QmlElement
@QmlUncreatable("The frame of the book makes it.")
class MakeBridge(Bridge):
    """From here to finished files, with one button or step by step."""

    changed = Signal()

    def __init__(self, hub: Hub, book: OpenBook, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self.book = book
        self._failure = ""
        self._choices = ChoicesBridge(hub, book, self)
        self._more = BookSettingsBridge(hub, book, self._choices, self)
        self._studio = StudioBridge(hub, book, self)
        self._chapters = Rows(
            ("chapter", "name", "symbol", "note", "done", "live", "track"),
            key="chapter",
            parent=self,
        )
        self._reader: tuple[str, str] | None = None
        """Who shall read this book, if that is somebody else than usual."""
        self._engine = EngineChoice(
            hub,
            lambda: self._settings.engine,
            lambda engine: self._choices.choose("engine", engine),
            language=self._language,
            parent=self,
        )
        self._model = ModelChoice(hub, self._who_reads, self._let_read, self)
        self._partly = PartlyBridge(hub, book, self._go, self._read_some, self)
        self._needs(book.project, book.chapters)
        self._likes(book.output, book.coming, hub.services.engines, hub.services.config)
        # What is installed or allowed decides what has to be fetched.
        services = hub.services
        for changed in (services.engines.changed, services.config.changed, services.configured):
            changed.connect(book.coming.refresh_if_wanted)
            changed.connect(book.coming_again.refresh_if_wanted)
        book.job_changed.connect(self._update)
        self._studio.changed.connect(self._show_chapters)

    def _update(self) -> None:
        self._show_chapters()
        self._engine.renew()
        self._model.renew()
        super()._update()

    @property
    def _plan(self) -> Plan | None:
        project, chapters = self.book.project.value, self.book.chapters.value
        return plan_of(project, chapters) if project and chapters is not None else None

    @property
    def _settings(self) -> ProductionSettings:
        return self._choices.settings

    @Property(ChoicesBridge, constant=True)
    def choices(self) -> QObject:
        """Who reads, how, what is heard around it, and which files come out."""
        return self._choices

    @Property(BookSettingsBridge, constant=True)
    def more(self) -> QObject:
        """Every other choice about the book, for those who want it."""
        return self._more

    @Property(EngineChoice, constant=True)
    def engine(self) -> QObject:
        """Where the voices come from."""
        return self._engine

    @Property(ModelChoice, constant=True)
    def model(self) -> QObject:
        """Who reads the book first, to find out who speaks and how."""
        return self._model

    @Property(StudioBridge, constant=True)
    def studio(self) -> QObject:
        """The work that is going on."""
        return self._studio

    def _language(self) -> str:
        return self._settings.language if self.book.project.value else ""

    def _who_reads(self) -> tuple[str, str]:
        config = self.hub.services.config.value
        usual = (config.llm_provider, config.llm_model) if config else ("", "")
        return self._reader or usual

    def _let_read(self, provider: str, model: str) -> None:
        self._reader = (provider, model)
        self._update()

    @Property(bool, notify=changed)
    def unread(self) -> bool:
        """Whether the button begins with reading the book."""
        plan = self._plan
        return plan is not None and plan.need is Need.READING

    # ---- what will happen ----

    @Property(str, notify=changed)
    def summary(self) -> str:
        """What the button leads to, in one breath."""
        plan = self._plan
        if plan is None:
            return ""
        engines = self.hub.services.engines.value or []
        return summary(plan, self._settings, engines, self._language())

    @Property(str, notify=changed)
    def way(self) -> str:
        """Which steps it takes."""
        plan = self._plan
        if plan is None:
            return ""
        return way(plan, self._settings.output.formats)

    @Property("QVariantList", notify=changed)
    def downloads(self) -> list[str]:
        """What the button fetches from the internet first: what it is, how much, from whom."""
        return fetched_first(self._coming)

    @Property(str, notify=changed)
    def downloadsInShort(self) -> str:  # noqa: N802
        """The same in one sentence."""
        return fetched_in_short(self._coming)

    @Property("QVariantList", notify=changed)
    def missing(self) -> list[str]:
        """What the recording has to do without, because nothing may be fetched."""
        return list(self._coming.notes) if self._coming else []

    @property
    def _coming(self) -> Announcement | None:
        return self.book.coming.value

    @Property(str, notify=changed)
    def button(self) -> str:
        """What the button says; nothing once everything is done."""
        plan = self._plan
        return button(plan) if plan else ""

    @Property(str, notify=changed)
    def doubts(self) -> str:
        """How many lines may have the wrong voice."""
        plan = self._plan
        lines = doubts(plan) if plan else 0
        return f"{count(lines, 'line')} may have the wrong voice." if lines else ""

    @Property(str, notify=changed)
    def folder(self) -> str:
        """Where the finished files are."""
        return self.book.project.value.output_folder if self.book.project.value else ""

    @Property(str, notify=changed)
    def obstacle(self) -> str:
        """Why nothing can be recorded with these choices, and what to do about it."""
        return self.book.project.value.obstacle if self.book.project.value else ""

    # ---- how it went ----

    @property
    def _last(self) -> Job | None:
        """The last thing that was done for the book, once it is over."""
        job = self.book.job
        return job if job and job.finished else None

    @Property(str, notify=changed)
    def failure(self) -> str:
        """Why it did not start."""
        return self._failure

    @Property("QVariantMap", notify=changed)
    def stopped(self) -> dict[str, str]:
        """What went wrong last time: ``title`` and ``text``; empty if nothing did."""
        job = self._last
        if job is None or job.state is not JobState.FAILED:
            return {}
        return {"title": _STOPPED.get(job.kind, "The last recording stopped"), "text": job.error}

    @Property("QVariantList", notify=changed)
    def outcome(self) -> list[str]:
        """What the last job has to say: its result, then anything worth knowing about it."""
        job = self._last
        if job is None or job.state is not JobState.SUCCEEDED or job.result is None:
            return []
        return [job.result.summary, *job.result.warnings]

    # ---- chapters ----

    def _show_chapters(self) -> None:
        plan, live = self._plan, self._studio.live
        self._chapters.show([self._row(c, live) for c in plan.included] if plan else [])

    def _row(self, chapter: ChapterInfo, live: int | None) -> dict[str, Any]:
        state = chapter_state(chapter, live=chapter.index == live)
        playable = chapter.has_audio and chapter.index != live
        return {
            "chapter": chapter.index,
            "name": state.name,
            "symbol": state.symbol,
            "note": state.note,
            "done": state.done,
            "live": chapter.index == live,
            "track": chapter_track_id(self.book.id, chapter.index) if playable else "",
        }

    @Property(QObject, constant=True)
    def chapters(self) -> QObject:
        """Every chapter and what it still needs; ``track`` is set if it can be heard."""
        return self._chapters

    @Slot(int)
    def hear(self, chapter: int) -> None:
        """Play a chapter, or pause it."""
        project, chapters = self.book.project.value, self.book.chapters.value
        if project and chapters:
            self.hub.audiobook.toggle(Recording.of(project, chapters), chapter)

    # ---- what the user can do ----

    @Slot()
    def start(self) -> None:
        """Go the whole way, as far as it is still missing."""
        self._go("make", None, False)

    def _go(self, name: str, chapters: list[int] | None, force: bool) -> None:
        provider, model = self._reader or ("", "")
        self._begin(
            name,
            lambda client: client.make(
                self.book.id, provider=provider, model=model, chapters=chapters, force=force
            ),
        )

    def _read_some(self, chapters: list[int]) -> None:
        provider, model = self._who_reads()
        self._begin(
            "some",
            lambda client: client.analyse(
                self.book.id, provider=provider, model=model, chapters=chapters
            ),
        )

    @Property(PartlyBridge, constant=True)
    def partly(self) -> QObject:
        """Some chapters instead of all, or all of them once more."""
        return self._partly

    # ---- step by step ----

    @Property("QVariantList", notify=changed)
    def steps(self) -> list[dict[str, str]]:
        """The steps one by one: ``kind``, ``label``, ``status``, ``action``."""
        plan, project = self._plan, self.book.project.value
        if plan is None or project is None:
            return []
        steps = single_steps(plan, project, self.book.output.value or [])
        return [{**step._asdict(), "kind": step.kind.value} for step in steps]

    @Slot(str)
    def take(self, step: str) -> None:
        """Take one step alone."""
        plan = self._plan
        if plan is None:
            return
        if step == JobKind.RENDER:
            self._begin(step, lambda client: client.render(self.book.id))
        elif step == JobKind.EXPORT:
            recorded = [c.index for c in plan.included if c.has_audio]
            # An audiobook with a hole in it must be asked for by naming its chapters.
            chapters = None if len(recorded) == len(plan.included) else recorded
            self._begin(step, lambda client: client.export(self.book.id, chapters=chapters))

    def _begin(self, name: str, work: "Callable[[Client], Job]") -> None:
        def refused(error: RecitaraError) -> None:
            self._failure = str(error)
            self.changed.emit()

        self._failure = ""
        self._start(name, work, refused=refused)
        self.changed.emit()

    @Slot()
    def openFolder(self) -> None:  # noqa: N802
        """Show the finished files in the file manager."""
        plan = self._plan
        waits = plan is not None and plan.need is not Need.NOTHING
        missing = "There are no finished files yet." if waits else "The folder is not there."
        open_folder(self.hub.notices, self.folder, missing)
