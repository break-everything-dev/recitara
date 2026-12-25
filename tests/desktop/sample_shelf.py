"""A shelf of books as somebody has after a few weeks, written by the real store.

The Canterville Ghost has text, a cast, scripts and two recorded chapters; the others show the
stages a book can be in. Speech and reading are fakes that take their time, so that progress
can be watched.
"""

import sys
import time
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import soundfile
from pydantic import BaseModel

sys.path.append(str(Path(__file__).parents[1] / "integration"))

from studio_fakes import (
    RATE,
    FakeModel,
    Sounds,
    ToneEngine,
    analyse_book,
    render_chapter,
    toolbox,
)
from window_builders import (
    canterville,
    canterville_cast,
    canterville_chapters,
    canterville_scripts,
    long_cast,
)

from recitara import casting, ingest, llm
from recitara.analysis import Analysis
from recitara.analysis.waiting import RepeatedProgress
from recitara.analysis.words import list_words
from recitara.contract.downloads import CATALOGUE, LISTENING, SOUNDS, Download
from recitara.contract.projects import AnalysisRecord, TimelineEntry
from recitara.contract.services import CatalogueEntry
from recitara.domain.book import (
    Book,
    BookMetadata,
    Chapter,
    Omission,
    Paragraph,
    ParagraphKind,
    SourceRef,
)
from recitara.domain.cast import Cast
from recitara.domain.engine import EngineInfo, EngineStatus, EngineTier
from recitara.domain.report import ChapterReport
from recitara.domain.script import ChapterScript, Segment, SegmentKind
from recitara.llm.relay import RelayModel
from recitara.ports import EngineUnavailableError
from recitara.project.folder import Project
from recitara.project.manifest import ExportedFile, ExportRecord, Manifest, RenderRecord
from recitara.project.stages import export_fingerprint, render_fingerprint, speech_fingerprint
from recitara.project.store import ProjectStore
from recitara.project.toolbox import Toolbox
from recitara.tts import registry

ENGINE = "kokoro"
THEN = datetime(2026, 1, 12, 18, 20, tzinfo=UTC)
FILLER = "The evening was quiet, and nobody in the house had anything to say about it. "
HOLMES = (
    "A Scandal in Bohemia",
    "The Red-Headed League",
    "A Case of Identity",
    "The Boscombe Valley Mystery",
    "The Five Orange Pips",
    "The Man with the Twisted Lip",
    "The Adventure of the Blue Carbuncle",
)


def build_shelf(home: Path, *, damaged: bool = False, true_sizes: bool = False) -> None:
    """Fill the library of a data folder. The last book is the one touched last.

    ``true_sizes`` makes finished files look as large as real ones. They take no room on most
    disks, but whoever copies them gets 400 MB of zeros, so tests do without.
    """
    store = ProjectStore(home / "projects")
    unread = (
        ("The Yellow Wallpaper", "Charlotte Perkins Gilman", ["The Yellow Wallpaper"], 6000, ()),
        (
            "The Strange Case of Dr Jekyll and Mr Hyde",
            "Robert Louis Stevenson",
            _numbered(10),
            2600,
            (),
        ),
        (
            "Frankenstein; Or, The Modern Prometheus",
            "Mary Wollstonecraft Shelley",
            ["Letter 1", "Letter 2", *_numbered(24)],
            3100,
            (),
        ),
        (
            "The War of the Worlds",
            "H. G. Wells",
            _numbered(27),
            2300,
            (
                "Chapter 9 is more than three times as long as most others. Perhaps a heading "
                "was missed.",
            ),
        ),
    )
    if damaged:
        broken = home / "projects" / "a-damaged-book"
        broken.mkdir(parents=True)
        (broken / "project.json").write_text("{", encoding="utf-8")
    for title, author, chapters, words, warnings in unread:
        _add(store, _book(title, author, chapters, words, warnings))
    holmes = _book("The Adventures of Sherlock Holmes", "Arthur Conan Doyle", HOLMES, 8500)
    _recorded(store, holmes, file_size=52_000_000 if true_sizes else 5_200)
    middlemarch = _book("Middlemarch", "George Eliot", _numbered(86), 3700)
    _add(store, middlemarch, cast=long_cast(), scripts=[_plain(c) for c in middlemarch.chapters])
    _half_recorded(store)


def _numbered(count: int) -> list[str]:
    return [f"Chapter {n + 1}" for n in range(count)]


def _book(title, author, chapters, words, warnings=()) -> Book:
    return Book(
        metadata=BookMetadata(title=title, author=author),
        chapters=tuple(_chapter(n, name, words) for n, name in enumerate(chapters)),
        warnings=warnings,
    )


def _chapter(index: int, title: str, words: int) -> Chapter:
    sentences = words // len(FILLER.split())
    body = (FILLER * sentences).strip()
    start = len(title) + 2
    places = [
        (0, len(title), ParagraphKind.HEADING),
        (start, start + len(body), ParagraphKind.BODY),
    ]
    return Chapter(
        index=index,
        title=title,
        text=f"{title}\n\n{body}",
        paragraphs=tuple(
            Paragraph(
                index=n,
                start=begin,
                end=end,
                kind=kind,
                source=SourceRef(file="book.txt", line=100 * index + 2 * n + 1),
            )
            for n, (begin, end, kind) in enumerate(places)
        ),
    )


def _plain(chapter: Chapter) -> ChapterScript:
    """The narrator reads everything."""
    return ChapterScript(
        chapter=chapter.index,
        segments=tuple(
            Segment(
                id=f"c{chapter.index}-p{p.index}-s0",
                start=p.start,
                end=p.end,
                paragraph=p.index,
                kind=SegmentKind.HEADING if p.index == 0 else SegmentKind.NARRATION,
            )
            for p in chapter.paragraphs
        ),
    )


def _add(store: ProjectStore, book: Book, *, cast: Cast | None = None, scripts=()) -> Project:
    def fill(project: Project) -> Manifest:
        project.source_dir.mkdir()
        (project.source_dir / "book.txt").write_text(book.chapters[0].text, encoding="utf-8")
        project.save_book(book)
        if cast:
            project.save_cast(cast)
        for script in scripts:
            project.save_script(script)
        return Manifest(
            id="draft",
            title=book.metadata.title,
            created_at=THEN,
            engine_in_use=ENGINE if cast else "",
            analysis=AnalysisRecord(model="home:small", finished_at=THEN) if cast else None,
        )

    return store.create(fill)


def _record(project: Project, chapter: int, report: ChapterReport, timeline=()) -> None:
    manifest, cast = project.manifest(), project.cast()
    parts = (project.chapter(chapter), project.script(chapter), cast, manifest)
    record = RenderRecord(
        fingerprint=render_fingerprint(*parts),
        speech=speech_fingerprint(*parts),
        engine=ENGINE,
        duration_s=report.duration_s,
        finished_at=THEN,
        timeline=tuple(timeline),
    )
    project.save_render(record, report)


def _recorded(store: ProjectStore, book: Book, file_size: int) -> None:
    cast = canterville_cast().model_copy(update={"title": book.metadata.title})
    project = _add(store, book, cast=cast, scripts=[_plain(c) for c in book.chapters])
    for n, _ in enumerate(book.chapters):
        _write_sound(project.audio_path(n), [(0.0, 2.0, 220.0)], 2.0)
        _record(project, n, ChapterReport(chapter=n, clips=(), duration_s=3300 + n * 95))
    project.output_dir.mkdir(exist_ok=True)
    files = []
    for n, chapter in enumerate(book.chapters):
        name = f"{n + 1:02} {chapter.title}.mp3"
        with (project.output_dir / name).open("wb") as file:
            file.truncate(file_size + n * file_size // 40)
        files.append(ExportedFile(name=name, chapter=n))
    chapters = tuple(range(len(book.chapters)))
    record = ExportRecord(
        fingerprint=export_fingerprint(project, project.manifest(), chapters),
        chapters=chapters,
        files=tuple(files),
        finished_at=THEN,
    )
    with project.changing() as changes:
        changes.set(export=record)


def _half_recorded(store: ProjectStore) -> None:
    book = Book(
        metadata=BookMetadata(title="The Canterville Ghost", author="Oscar Wilde", year="1887"),
        chapters=tuple(canterville_chapters()),
        omissions=tuple(Omission.model_validate(o) for o in canterville()["omissions"]),
    )
    project = _add(store, book, cast=canterville_cast(), scripts=canterville_scripts())
    for recording in canterville()["recordings"]:
        report = ChapterReport.model_validate(recording["report"])
        timeline = [TimelineEntry.model_validate(t) for t in recording["timeline"]]
        pitches = {name: 110 + 12 * n for n, name in enumerate({c.speaker for c in report.clips})}
        speakers = {clip.segment_ids[0]: clip.speaker for clip in report.clips}
        tones = [(t.start_s, t.end_s, pitches[speakers[t.segment_id]]) for t in timeline]
        _write_sound(project.audio_path(report.chapter), tones, report.duration_s)
        _record(project, report.chapter, report, timeline)
    with project.changing() as changes:
        changes.set(pronunciations={})


def _write_sound(path: Path, tones: list[tuple[float, float, float]], duration: float) -> None:
    """A quiet tone for every line, as high as its voice."""
    path.parent.mkdir(exist_ok=True)
    samples = np.zeros(int(duration * RATE), dtype=np.float32)
    for start, end, pitch in tones:
        first, last = int(start * RATE), int(end * RATE)
        samples[first:last] = 0.05 * np.sin(2 * np.pi * pitch * np.arange(last - first) / RATE)
    soundfile.write(path, samples, RATE, format="FLAC")


class People(BaseModel):
    """What the sample asks somebody who reads by hand."""

    names: list[str]


class SampleEngine(ToneEngine):
    """A tone engine that looks like a real one."""

    def __init__(self, info, status: EngineStatus) -> None:
        super().__init__(info.id)
        self._info = info
        self.become(status)

    def become(self, status: EngineStatus) -> None:
        """Be installed, or removed."""
        self._status = status
        self.available = status.available

    def status(self) -> EngineStatus:
        return self._status

    def cast_voice(self, design, *, taken=(), seed=0):
        # The cast of the sample was made for real voices.
        ours = [voice for voice in taken if "hz" in voice.params]
        return super().cast_voice(design, taken=ours, seed=seed)

    def synthesise(self, request):
        voice = request.voice
        if "hz" not in voice.params:
            pitch = 100 + sum(voice.label.encode()) % 200
            voice = voice.model_copy(update={"params": {"hz": pitch}})
        return super().synthesise(replace(request, voice=voice))


_READY = {ENGINE, "piper", "espeak"}


def _status(info: EngineInfo, *, ready: bool) -> EngineStatus:
    """What the real engines say about themselves."""
    local = info.tier is EngineTier.LOCAL
    if ready:
        return EngineStatus(available=True, can_remove=local)
    if local:
        command = f"uv run recitara engines install {info.id}"
        return EngineStatus(
            available=False, reason="It is not installed yet.", fix=command, can_install=True
        )
    if info.tier is EngineTier.CLASSIC:
        reason = f"The program {info.id} was not found."
        return EngineStatus(available=False, reason=reason, fix=f"sudo apt install {info.id}")
    if info.id == "openai-compatible":
        reason, fix = "No server address has been set.", "Enter the address in the settings."
    else:
        reason = f"No {info.name} key has been set."
        fix = f"Get a key at https://example.org/{info.id} and enter it in the settings."
    return EngineStatus(available=False, reason=reason, fix=fix)


class SampleInternet:
    """What can be fetched, and has been unless the computer is ``new``."""

    def __init__(self, pace_s: float, *, new: bool) -> None:
        self._pace_s = pace_s
        self._here = set() if new else {LISTENING, SOUNDS, CATALOGUE}

    def describe(self, what: str) -> Download:
        name, about, size_mb, *hosts = {
            LISTENING: (
                "the listening model",
                "It listens to every line and compares it with the page.",
                148,
                "huggingface.co",
            ),
            SOUNDS: (
                "all background sounds",
                "Rain, wind, clocks and the like, recorded and free of copyright.",
                190,
                "huggingface.co",
                "upload.wikimedia.org",
            ),
            CATALOGUE: (
                "the catalogue of Project Gutenberg",
                "With it, books are found without asking anybody.",
                5.6,
                "www.gutenberg.org",
            ),
        }[what]
        return Download(
            id=what, name=name, about=about, size_mb=size_mb, hosts=hosts, here=what in self._here
        )

    def fetch(self, what: str, progress=None) -> None:
        if what in self._here:
            return
        for done in range(0, 101, 5):
            if progress:
                progress.update("download", done, 100, f"{self.describe(what).name}")
            time.sleep(self._pace_s)
        self._here.add(what)


def sample_tools(pace_s: float = 0.0, *, new: bool = False) -> Toolbox:
    """Fakes that behave like the real thing; every line takes ``pace_s`` seconds.

    On a ``new`` computer nothing has been fetched from the internet yet.
    """
    internet = SampleInternet(pace_s, new=new)
    engines = {
        info.id: SampleEngine(info, _status(info, ready=info.id in _READY))
        for info in registry.list_engines()
    }
    if new:
        voices = EngineStatus(
            available=False,
            reason="Its voices are missing.",
            can_install=True,
            fetched_when_needed=True,
        )
        engines["kokoro"].become(voices)

    def set_up(engine: str, *, ready: bool) -> None:
        engines[engine].become(_status(engines[engine].info, ready=ready))

    def install(engine: str, progress=None) -> None:
        for done in range(0, 101, 5):
            if progress:
                progress.update("download", done, 100, f"{done} of about 100 MB")
            time.sleep(pace_s)
        if engine == "qwen3":
            raise EngineUnavailableError("The disk is full. Free some space and start again.")
        set_up(engine, ready=True)

    def set_keys(engine: str, keys) -> None:
        if engine in engines and engines[engine].info.tier is EngineTier.REMOTE:
            needed = "base_url" if engine == "openai-compatible" else "api_key"
            set_up(engine, ready=bool(keys.get(needed)))

    def create_model(config):
        # By hand is the real thing; whoever tries it is the model.
        return llm.create_language_model(config) if config.provider == "relay" else FakeModel()

    def read(book, model, *, progress=None, **options) -> Analysis:
        if isinstance(model, RelayModel):
            if progress:  # As the real one does, or nobody could stop it while it waits.
                model.while_waiting = RepeatedProgress(progress).waits_for
            for chapter in book.chapters[:2]:
                model.complete(system="You read a book.", prompt=chapter.text, schema=People)
        texts = [c.text for c in canterville_chapters()]
        for number, chapter in enumerate(book.chapters):
            for part in range(10):
                if progress:
                    done, total = number * 10 + part, len(book.chapters) * 10
                    progress.update("analyse", done, total, f"{chapter.title}: who is speaking")
                time.sleep(pace_s / 2)
        if [c.text for c in book.chapters] == texts:
            return Analysis(cast=canterville_cast(), scripts=tuple(canterville_scripts()))
        return analyse_book(book, model, progress=progress, **options)

    def record(*parts, progress=None, **options):
        class Slowly:
            def update(self, *news) -> None:
                if progress:
                    progress.update(*news)
                time.sleep(pace_s)

        return render_chapter(*parts, progress=Slowly(), **options)

    found = [
        CatalogueEntry(
            id=number,
            title=title,
            author=author,
            url=f"https://www.gutenberg.org/ebooks/{number}",
        )
        for number, title, author in (
            (158, "Emma", "Jane Austen"),
            (1342, "Pride and Prejudice", "Jane Austen"),
            (161, "Sense and Sensibility", "Jane Austen"),
        )
    ]

    def search(_: str) -> list[CatalogueEntry]:
        internet.fetch(CATALOGUE)
        return found

    return toolbox(
        *engines.values(),
        install_engine=install,
        remove_engine=lambda engine: set_up(engine, ready=False),
        set_speech_keys=set_keys,
        load_book=ingest.load_book,
        extract_cover=ingest.extract_cover,
        list_providers=llm.list_providers,
        search_gutenberg=search,
        listening_model=lambda name="auto", language="en": internet.describe(LISTENING),
        fetch_listening_model=lambda name="auto", language="en", progress=None: internet.fetch(
            LISTENING, progress
        ),
        sounds_to_fetch=lambda library, wishes: (
            internet.describe(SOUNDS)
            if wishes is None
            else internet.describe(SOUNDS).model_copy(
                update={"name": "background sounds for this book", "size_mb": 12, "at_most": True}
            )
        ),
        fetch_all_sounds=lambda progress: internet.fetch(SOUNDS, progress),
        catalogue=lambda: internet.describe(CATALOGUE),
        fetch_catalogue=lambda progress: internet.fetch(CATALOGUE, progress),
        create_language_model=create_model,
        analyse_book=read,
        # Found by rule: nobody here could answer questions about them.
        list_words=lambda book, _, **options: list_words(book, None, **options),
        export_cast=casting.export_cast,
        import_cast=casting.import_cast,
        merge_cast=casting.merge_cast,
        render_chapter=record,
        create_sound_library=lambda _: Sounds(),
    )
