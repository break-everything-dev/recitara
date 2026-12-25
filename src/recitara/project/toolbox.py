"""Everything the use cases need from the feature packages, in one replaceable box.

The protocols repeat the public signatures as the use cases call them, so the type checker
compares the two. Tests pass a box of fakes; nothing is ever patched.
"""

# ruff: noqa: D102 -- the protocols say where to read about their one method.

from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from recitara import analysis, casting, export, ingest, llm, render, soundscape, validation
from recitara.analysis.words import list_words
from recitara.contract.casts import MergeReport
from recitara.contract.downloads import Download
from recitara.contract.projects import IngestOptions
from recitara.contract.services import CatalogueEntry
from recitara.domain.book import Book, BookMetadata, Chapter
from recitara.domain.cast import Cast, Character
from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineInfo
from recitara.domain.pronunciation import WordList
from recitara.domain.script import ChapterScript
from recitara.domain.settings import OutputSettings, ProductionSettings
from recitara.ingest import gutenberg
from recitara.ports import (
    LanguageModel,
    Progress,
    Recogniser,
    SoundLibrary,
    SoundWish,
    SpeechEngine,
)
from recitara.speechtext import Lexicon
from recitara.tts import credentials, registry


class LoadBook(Protocol):
    """See ``recitara.ingest.load_book``."""

    def __call__(
        self,
        paths: Sequence[Path],
        *,
        options: IngestOptions | None = None,
        progress: Progress | None = None,
    ) -> Book: ...


class AnalyseBook(Protocol):
    """See ``recitara.analysis.analyse_book``."""

    def __call__(
        self,
        book: Book,
        model: LanguageModel | None,
        *,
        existing_cast: Cast | None = None,
        chapters: Sequence[int] | None = None,
        cache_dir: Path | None = None,
        progress: Progress | None = None,
    ) -> analysis.Analysis: ...


class ListWords(Protocol):
    """See ``recitara.analysis.words.list_words``."""

    def __call__(
        self,
        book: Book,
        model: LanguageModel | None,
        *,
        cast: Cast | None = None,
        cache_dir: Path | None = None,
        progress: Progress | None = None,
    ) -> WordList: ...


class GetEngine(Protocol):
    """See ``recitara.tts.registry.get_engine``."""

    def __call__(self, engine_id: str, *, language: str = "") -> SpeechEngine:
        """Find an engine."""
        ...


class AssignVoices(Protocol):
    """See ``recitara.casting.assign_voices``."""

    def __call__(
        self,
        cast: Cast,
        engine: SpeechEngine,
        *,
        seed: int = 0,
        only: Collection[str] | None = None,
        force: bool = False,
    ) -> Cast: ...


class RenderChapter(Protocol):
    """See ``recitara.render.render_chapter``."""

    def __call__(
        self,
        chapter: Chapter,
        script: ChapterScript,
        cast: Cast,
        settings: ProductionSettings,
        *,
        engine: SpeechEngine,
        sounds: SoundLibrary | None,
        recogniser: Recogniser | None,
        target: Path,
        cache_dir: Path,
        lexicon: Lexicon | None = None,
        progress: Progress | None = None,
    ) -> render.RenderedChapter: ...


class RenderSegment(Protocol):
    """See ``recitara.render.render_segment``."""

    def __call__(
        self,
        chapter: Chapter,
        script: ChapterScript,
        segment_id: str,
        cast: Cast,
        settings: ProductionSettings,
        *,
        engine: SpeechEngine,
        cache_dir: Path,
        lexicon: Lexicon | None = None,
    ) -> AudioClip: ...


class ExportBook(Protocol):
    """See ``recitara.export.export_book``."""

    def __call__(
        self,
        metadata: BookMetadata,
        chapters: Sequence[export.FinishedChapter],
        settings: OutputSettings,
        out_dir: Path,
        *,
        cover: Path | None = None,
        credits: str = "",
        progress: Progress | None = None,
    ) -> list[Path]: ...


class ListeningModel(Protocol):
    """See ``recitara.validation.listening_model``."""

    def __call__(self, name: str = "auto", language: str = "en") -> Download | None: ...


class FetchListeningModel(Protocol):
    """See ``recitara.validation.fetch_listening_model``."""

    def __call__(
        self, name: str = "auto", language: str = "en", *, progress: Progress | None = None
    ) -> None: ...


class InstallEngine(Protocol):
    """See ``recitara.tts.registry.install_engine``."""

    def __call__(self, engine_id: str, *, progress: Progress | None = None) -> None: ...


@dataclass(frozen=True)
class Toolbox:
    """The feature packages as seen by the use cases. The defaults are the real ones."""

    load_book: LoadBook = ingest.load_book
    search_gutenberg: Callable[[str], list[CatalogueEntry]] = gutenberg.search
    catalogue: Callable[[], Download] = gutenberg.describe_catalogue
    fetch_catalogue: Callable[[Progress], None] = gutenberg.fetch_catalogue
    download_gutenberg: Callable[[int, Path], Path] = gutenberg.download
    extract_cover: Callable[[Path], bytes | None] = ingest.extract_cover
    list_providers: Callable[[], list[llm.ProviderInfo]] = llm.list_providers
    create_language_model: Callable[[llm.LanguageModelConfig], LanguageModel] = (
        llm.create_language_model
    )
    list_models: Callable[[llm.LanguageModelConfig], list[str]] = llm.list_models
    analyse_book: AnalyseBook = analysis.analyse_book
    list_words: ListWords = list_words
    design_voice: Callable[[Character], Character] = casting.design_voice
    assign_voices: AssignVoices = casting.assign_voices
    export_cast: Callable[[Cast, Path], Path] = casting.export_cast
    import_cast: Callable[[Path, Path], Cast] = casting.import_cast
    merge_cast: Callable[[Cast, Cast], tuple[Cast, MergeReport]] = casting.merge_cast
    list_engines: Callable[[], list[EngineInfo]] = registry.list_engines
    get_engine: GetEngine = registry.get_engine
    install_engine: InstallEngine = registry.install_engine
    remove_engine: Callable[[str], None] = registry.remove_engine
    set_speech_keys: Callable[[str, Mapping[str, str]], None] = credentials.set_credentials
    create_recogniser: Callable[[str], Recogniser | None] = validation.create_recogniser
    listening_model: ListeningModel = validation.listening_model
    fetch_listening_model: FetchListeningModel = validation.fetch_listening_model
    create_sound_library: Callable[[soundscape.SoundscapeConfig], SoundLibrary] = (
        soundscape.create_library
    )
    sounds_to_fetch: Callable[[SoundLibrary, Iterable[SoundWish] | None], Download | None] = (
        soundscape.sounds_to_fetch
    )
    fetch_all_sounds: Callable[[Progress], None] = soundscape.fetch_all_sounds
    render_chapter: RenderChapter = render.render_chapter
    render_segment: RenderSegment = render.render_segment
    export_book: ExportBook = export.export_book
