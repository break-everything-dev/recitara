"""What every use case shares: the projects, the configuration and the tools."""

import logging
import threading
from collections.abc import Iterator
from contextlib import contextmanager

from recitara.contract.downloads import Download, megabytes
from recitara.contract.services import NO_MODEL
from recitara.contract.wording.format import join
from recitara.domain.engine import EngineTier
from recitara.domain.report import ChapterReport
from recitara.domain.settings import ProductionSettings
from recitara.fetch import DownloadError
from recitara.internet import OfflineError, is_offline
from recitara.llm import LanguageModelConfig
from recitara.ports import (
    EngineUnavailableError,
    LanguageModel,
    Progress,
    Recogniser,
    SoundLibrary,
    SpeechEngine,
)
from recitara.project.by_hand import RELAY
from recitara.project.config import ConfigStore
from recitara.project.engines import EnginePool, SharedEngine
from recitara.project.folder import Project
from recitara.project.manifest import Manifest
from recitara.project.memory import give_back
from recitara.project.store import ProjectStore
from recitara.project.toolbox import Toolbox
from recitara.project.vault import KeyStoreError
from recitara.soundscape import SoundscapeConfig

log = logging.getLogger(__name__)

_KEEP_LOADED_S = 60.0
_CONNECTION = "Check your connection and start again: what has arrived is kept."
_WEEK_S = 7 * 24 * 3600.0
"""How long a person may take to answer by hand."""
_SERVER_OF_YOUR_OWN = "openai-compatible"

log = logging.getLogger(__name__)


class Workspace:
    """Opens projects and provides the outside services, configured as the user wants."""

    def __init__(self, store: ProjectStore, config: ConfigStore, tools: Toolbox) -> None:
        self.store = store
        self.config = config
        self.tools = tools
        # Not through ``get_engine``: the pool asks while it is locked, and handing over new keys
        # locks it, too. Whoever borrows an engine has seen to the keys before.
        self.engines = EnginePool(lambda engine_id: self.tools.get_engine(engine_id))
        self._shared: tuple[int, ...] | None = None
        self._sharing = threading.Lock()
        self._recognisers: dict[str, Recogniser | None] = {}
        self._sounds: tuple[SoundscapeConfig, SoundLibrary] | None = None

    def get_engine(self, engine_id: str, *, language: str = "") -> SpeechEngine:
        """Return an engine that has been given its keys, but may still be unavailable.

        With a ``language``, only one that can read it.
        """
        self._share_speech_keys()
        return self.tools.get_engine(engine_id, language=language)

    @contextmanager
    def borrow(self, engine_id: str) -> Iterator[SharedEngine]:
        """Borrow an engine by its id, whether or not it can be used right now."""
        self._share_speech_keys()
        with self.engines.use(engine_id) as engine:
            yield engine

    @contextmanager
    def engine_for(
        self, project: Project, *, speaks: bool = True, progress: Progress | None = None
    ) -> Iterator[SharedEngine]:
        """Borrow the project's speech engine, ready for use, and remember what 'auto' meant.

        With ``progress``, voices that only have to be downloaded are. That takes minutes, so
        nobody else gets it by surprise. Casting needs an engine that never ``speaks``, and can
        be done without them.
        """
        with self.engines.use(self.fitting_engine(project).info.id) as engine:
            status = engine.status()
            if status.fetched_when_needed and progress is not None:
                self._fetch_voices(project, engine, progress)
                status = engine.status()
            if status.fetched_when_needed and speaks:
                raise EngineUnavailableError(
                    f"The voices of {engine.info.name} are not on this computer yet. The first "
                    f"recording downloads them ({megabytes(engine.info.download_mb)} from "
                    f"{join(engine.info.hosts)})."
                )
            if not status.is_at_hand:
                advice = [status.fix, self._voices_here(project) if is_offline() else ""]
                raise EngineUnavailableError(
                    " ".join(
                        filter(
                            None, [f"{engine.info.name} cannot be used: {status.reason}", *advice]
                        )
                    )
                )
            if project.manifest().engine != engine.info.id:
                with project.changing() as changes:
                    changes.set(engine_in_use=engine.info.id)
            yield engine

    def fitting_engine(self, project: Project) -> SpeechEngine:
        """Return the engine that would speak a book, whether or not it can now."""
        manifest = project.manifest()
        return self.get_engine(self._engine_id(manifest), language=manifest.settings.language)

    def _fetch_voices(self, project: Project, engine: SharedEngine, progress: Progress) -> None:
        try:
            self.tools.install_engine(engine.info.id, progress=progress)
        except DownloadError as error:
            raise EngineUnavailableError(
                " ".join(filter(None, [f"{error}.", _CONNECTION, self._voices_here(project)]))
            ) from error

    def _voices_here(self, project: Project) -> str:
        """Say what else could speak the book right now, for somebody who cannot go online."""
        language = project.manifest().settings.language
        ready = [
            f"{info.name} ({info.id})"
            for info in self.tools.list_engines()
            if info.tier is not EngineTier.REMOTE
            and info.capabilities.speaks(language)
            and self.get_engine(info.id).status().available
        ]
        return f"These voices are on this computer: {join(ready)}." if ready else ""

    def fetch_readers(self, project: Project, progress: Progress) -> None:
        """Fetch whom an engine imitates, for one that has them apart from its voices.

        A book that is cast needs none of them, so a failure stops only who does: the casting.
        """
        engine = self.fitting_engine(project)
        if engine.status().still_to_fetch:
            try:
                self.tools.install_engine(engine.info.id, progress=progress)
            except (OfflineError, DownloadError) as error:
                log.info("Casting has to do with the readers that are here: %s", error)

    def _engine_id(self, manifest: Manifest) -> str:
        if manifest.settings.engine != "auto":
            return manifest.settings.engine
        return manifest.engine_in_use if self._usable(manifest.engine_in_use) else "auto"

    def _usable(self, engine_id: str) -> bool:
        if not engine_id:
            return False
        try:
            with self.borrow(engine_id) as engine:
                return engine.status().is_at_hand
        except EngineUnavailableError:
            return False

    def language_model(self, provider: str = "", model: str = "") -> LanguageModel | None:
        """Return the language model to read with, or ``None`` to read by rules.

        Without arguments the user's defaults apply. Another provider than the default one
        does not inherit the default's model name or address.
        """
        config = self.config.load()
        chosen = provider or config.llm_provider
        if chosen == NO_MODEL:
            return None
        usual = chosen == config.llm_provider
        return self.tools.create_language_model(
            LanguageModelConfig(
                provider=chosen,
                model=model or (config.llm_model if usual else ""),
                base_url=self.model_address(chosen),
                api_key=self.config.key(chosen),
                context_tokens=config.llm_context_tokens if usual else None,
                **({"timeout_s": _WEEK_S} if chosen == RELAY else {}),
            )
        )

    def model_address(self, provider: str) -> str:
        """Return the address the user gave for a provider, or ``""`` for the usual one."""
        config = self.config.load()
        return config.llm_base_url if provider == config.llm_provider else ""

    def sounds(self) -> SoundLibrary:
        """Return the sound library."""
        config = self.config.load()
        wanted = SoundscapeConfig(
            allow_download=config.allow_sound_download and not is_offline(),
            user_folder=config.sound_folder,
        )
        if self._sounds is None or self._sounds[0] != wanted:
            self._sounds = (wanted, self.tools.create_sound_library(wanted))
        return self._sounds[1]

    def recogniser(self, name: str = "auto") -> Recogniser | None:
        """Return the speech recogniser, or ``None`` if none is installed."""
        # A missing one is looked for again: the user may have installed it meanwhile.
        if self._recognisers.get(name) is None:
            self._recognisers[name] = self.tools.create_recogniser(name)
        return self._recognisers[name]

    def listening_model(self, settings: ProductionSettings) -> Download | None:
        """Describe the model that checks a book, or ``None`` if none does, or can."""
        checks = settings.validation
        if not checks.enabled:
            return None
        return self.tools.listening_model(checks.recogniser, settings.language)

    def fetch_ears(self, settings: ProductionSettings, progress: Progress) -> None:
        """Fetch that model. Without it a book can be recorded all the same, and checked later."""
        model = self.listening_model(settings)
        if model is None or model.here:
            return
        try:
            self.tools.fetch_listening_model(
                settings.validation.recogniser, settings.language, progress=progress
            )
        except (OfflineError, DownloadError) as error:
            log.warning("Recording without checks: %s", error)

    def ears(self, settings: ProductionSettings) -> tuple[Recogniser | None, bool]:
        """Return who listens to a recording, and whether somebody will have to do it later."""
        checks = settings.validation
        recogniser = self.recogniser(checks.recogniser) if checks.enabled else None
        if recogniser is None:
            return None, False
        model = self.listening_model(settings)
        missing = model is not None and not model.here
        return (None, True) if missing else (recogniser, False)

    def can_catch_up(
        self, settings: ProductionSettings, report: ChapterReport | None, *, at_once: bool = False
    ) -> bool:
        """Whether a chapter that nobody listened to can be checked now.

        The listening model has to be here, or, unless it is to be ``at_once``, to be had.
        """
        if report is None or not report.waits_for_check:
            return False
        model = self.listening_model(settings)
        return model is not None and (model.here or not (at_once or is_offline()))

    def _share_speech_keys(self) -> None:
        """Hand the stored keys to the speech services, again whenever the file changed.

        The command line, another window or an editor may have written it. Keys from the
        environment are not handed over: the engines look there themselves, because the
        environment may differ from job to job.

        Whoever comes while that is going on waits, or they would find an engine without its key.
        """
        with self._sharing:
            self._share_if_changed()

    def _share_if_changed(self) -> None:
        version = self.config.version()
        if version == self._shared:
            return
        first, self._shared = self._shared is None, version
        for info in self.tools.list_engines():
            if info.tier is not EngineTier.REMOTE:
                continue
            values = self._speech_keys(info.id)
            if info.id == _SERVER_OF_YOUR_OWN:
                config = self.config.load()
                own = {"base_url": config.speech_base_url, "model": config.speech_model}
                values |= {name: value for name, value in own.items() if value}
            self.tools.set_speech_keys(info.id, values)
            if not first:
                self.engines.forget(info.id)

    def _speech_keys(self, engine_id: str) -> dict[str, str]:
        """Return the stored keys of a service, or none if the credential store stays shut.

        That must not keep anybody from an engine that needs no key. The service itself then says
        that it has none, and the log why.
        """
        try:
            return self.config.stored_keys_of(engine_id)
        except KeyStoreError as error:
            log.warning("no key for %s: %s", engine_id, error)
            self._shared = None  # Ask again next time.
            return {}

    def release_unused(self) -> None:
        """Take models out of memory that have not been used for a minute.

        Call it only while nothing is being recorded.
        """
        closed = self.engines.close(unused_for_s=_KEEP_LOADED_S)
        if closed or self._recognisers:
            self._recognisers.clear()
            give_back()

    def close(self) -> None:
        """Release models and processes."""
        self.engines.close()
