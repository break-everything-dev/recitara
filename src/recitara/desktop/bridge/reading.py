"""The first reading: who speaks, in what way, and what can be heard around them."""

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QmlElement

from recitara.contract.jobs import Job, JobState, Question
from recitara.desktop.bridge.base import Bridge
from recitara.desktop.bridge.chapter_choice import ChapterChoice
from recitara.desktop.bridge.hub import Hub
from recitara.desktop.bridge.jobs import now
from recitara.desktop.bridge.model_choice import ModelChoice
from recitara.desktop.bridge.open_book import OpenBook
from recitara.desktop.bridge.qt import Property, QmlUncreatable
from recitara.desktop.model import text_page as says
from recitara.desktop.model.job_progress import describe_job, progress_line
from recitara.ports import RecitaraError

QML_IMPORT_NAME = "Recitara.Bridge"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
@QmlUncreatable("The bridge of the text has it.")
class ReadingBridge(Bridge):
    """Starts the reading, shows how far it is, and carries questions to a chat and back."""

    changed = Signal()

    def __init__(self, hub: Hub, book: OpenBook, parent: QObject | None = None) -> None:
        super().__init__(hub, parent)
        self._book = book
        self._chosen: tuple[str, str] | None = None
        self._refused = ""
        self._stopping = ""
        self._last: tuple[str, Question] | None = None
        self._answered: tuple[str, int, int] | None = None
        self._problem = ""
        self._models = ModelChoice(hub, self._choice, self._choose, self)
        self._some = ChapterChoice(hub, book, self._read, parent=self)
        book.job_changed.connect(self._update)
        hub.jobs.tick.connect(self._update)
        self._needs(book.project, book.chapters, hub.services.config)

    def _update(self) -> None:
        job = self._job
        if job and job.question and not job.finished:
            self._last = (job.id, job.question)
        self._models.renew()
        super()._update()

    @property
    def _job(self) -> Job | None:
        return says.reading_of(self._book.job)

    # ---- whose work it is ----

    def _choice(self) -> tuple[str, str]:
        config = self.hub.services.config.value
        usual = (config.llm_provider, config.llm_model) if config else ("", "")
        return self._chosen or usual

    def _choose(self, provider: str, model: str) -> None:
        self._chosen = (provider, model)
        self._update()

    @Property(ModelChoice, constant=True)
    def models(self) -> ModelChoice:
        """Who could read the book."""
        return self._models

    @Property(bool, notify=changed)
    def done(self) -> bool:
        """Whether the book has been read."""
        project = self._book.project.value
        return project is not None and project.stages.analysed.done

    @Property(str, notify=changed)
    def partly(self) -> str:
        """How many chapters have been read, if it is some but not all."""
        return says.read_so_far(self._book.chapters.value or [])

    @Property(str, notify=changed)
    def reader(self) -> str:
        """Who has read it."""
        project = self._book.project.value
        return says.who_read(project.analysis) if project else ""

    @Property(ChapterChoice, constant=True)
    def some(self) -> ChapterChoice:
        """Some chapters instead of all."""
        return self._some

    @Slot()
    def start(self) -> None:
        """Have the book read, or read again."""
        self._read(None)

    def _read(self, chapters: list[int] | None) -> None:
        provider, model = self._choice()
        self._refused = ""
        self._set_busy("start")
        self.changed.emit()

        def begun(job: Job) -> None:
            self._set_busy("")
            self.hub.jobs.remember(job)

        def refused(error: RecitaraError) -> None:
            self._refused = str(error)
            self._set_busy("")
            self.changed.emit()

        self.hub.link.ask(
            lambda client: client.analyse(
                self._book.id, provider=provider, model=model, chapters=chapters
            ),
            begun,
            refused,
        )

    @Property(str, notify=changed)
    def refusal(self) -> str:
        """Why the reading did not start."""
        return self._refused

    # ---- how far it is ----

    @Property(bool, notify=changed)
    def working(self) -> bool:
        """Whether the book is being read, or waits for its turn."""
        return self._job is not None and not self._job.finished

    @Property(str, notify=changed)
    def work(self) -> str:
        """What is being done."""
        return describe_job(self._job) if self._job else ""

    @Property(str, notify=changed)
    def detail(self) -> str:
        """Which chapter, or which question."""
        chapters = self._book.chapters.value or []
        return says.reading_detail(self._job, chapters) if self._job else ""

    @Property(str, notify=changed)
    def timeLeft(self) -> str:  # noqa: N802
        """How far, and how long still."""
        return progress_line(self._job, now()) if self._job else ""

    @Property(float, notify=changed)
    def share(self) -> float:
        """How much of it is done, from 0 to 1."""
        return self._job.share if self._job else 0.0

    @Property(bool, notify=changed)
    def unsized(self) -> bool:
        """Whether nobody knows how much there is to do."""
        job = self._job
        return job is not None and (job.total == 0 or job.state is JobState.QUEUED)

    @Property(bool, notify=changed)
    def stopping(self) -> bool:
        """Whether it was told to stop, and has not yet."""
        return self._job is not None and self._job.id == self._stopping

    @Slot()
    def stop(self) -> None:
        """Stop reading. What was finished is kept."""
        job = self._job
        if job and not job.finished:
            self._stopping = job.id
            self.changed.emit()
            self.hub.jobs.cancel(job, self._not_stopped)

    def _not_stopped(self, error: RecitaraError) -> None:
        self._stopping = ""
        self.changed.emit()
        self.hub.notices.problem(error)

    @Property(str, notify=changed)
    def failure(self) -> str:
        """Why the last reading stopped."""
        return says.stopped_because(self._job)

    @Property("QVariantList", notify=changed)
    def outcome(self) -> list[str]:
        """What the last reading has to say: a summary, and then what is worth knowing."""
        job = self._job
        if job is None or job.state is not JobState.SUCCEEDED or job.result is None:
            return []
        return [job.result.summary, *job.result.warnings]

    # ---- questions carried by hand ----

    @property
    def _question(self) -> Question | None:
        """The question that waits. While an answer is checked, it is still the last one."""
        job = self._job
        if job is None or job.finished:
            return None
        if job.question:
            return job.question
        return self._last[1] if self._last and self._last[0] == job.id else None

    @Property("QVariantMap", notify=changed)
    def question(self) -> dict[str, object]:
        """What waits for an answer.

        ``number``, ``text``, ``length`` in words, ``file`` for an answer in a file; ``refused``
        says why the last answer could not be used, and ``note`` what became of the question before.
        """
        question = self._question
        if question is None:
            return {}
        return {
            "number": question.number,
            "text": question.text,
            "length": says.question_length(question.text),
            "file": question.answer_file,
            "refused": "" if self.checking else question.refused,
            "note": question.note,
        }

    @Property(bool, notify=changed)
    def checking(self) -> bool:
        """Whether an answer is on its way, or is being looked at."""
        question, job = self._question, self._job
        if question is None or job is None:
            return False
        return self._answered == (job.id, question.number, question.refusals)

    @Property(str, notify=changed)
    def answerProblem(self) -> str:  # noqa: N802
        """Why the answer did not arrive."""
        return self._problem

    @Slot()
    def copyQuestion(self) -> None:  # noqa: N802
        """Put the question on the clipboard."""
        if self._question:
            QGuiApplication.clipboard().setText(self._question.text)

    @Slot()
    def copyComplaint(self) -> None:  # noqa: N802
        """Put on the clipboard what the chat should know about its answer."""
        if self._question:
            QGuiApplication.clipboard().setText(self._question.complaint)

    @Slot(str)
    def answer(self, text: str) -> None:
        """Hand in what the chat answered."""
        job, question = self._job, self._question
        if job is None or question is None or not text.strip():
            return
        self._answered, self._problem = (job.id, question.number, question.refusals), ""
        self.changed.emit()

        def refused(error: RecitaraError) -> None:
            self._answered, self._problem = None, str(error)
            self.changed.emit()

        self.hub.link.ask(
            lambda client: client.answer(job.id, text), self.hub.jobs.remember, refused
        )
