"""What every use case shares: the projects, the configuration and the tools."""

from collections.abc import Iterator
from contextlib import contextmanager

from recitara.domain.engine import EngineTier
from recitara.llm import LanguageModelConfig
from recitara.ports import (
    EngineUnavailableError,
    LanguageModel,
    Recogniser,
    SoundLibrary,
    SpeechEngine,
)
from recitara.project.by_hand import RELAY
from recitara.project.config import NO_MODEL, ConfigStore
from recitara.project.engines import EnginePool, SharedEngine
from recitara.project.folder import Project
from recitara.project.manifest import Manifest
from recitara.project.memory import give_back
from recitara.project.store import ProjectStore
from recitara.project.toolbox import Toolbox
from recitara.soundscape import SoundscapeConfig

_KEEP_LOADED_S = 60.0
_WEEK_S = 7 * 24 * 3600.0
"""How long a person may take to answer by hand."""
_SERVER_OF_YOUR_OWN = "openai-compatible"


class Workspace:
    """Opens projects and provides the outside services, configured as the user wants."""

    def __init__(self, store: ProjectStore, config: ConfigStore, tools: Toolbox) -> None:
        self.store = store
        self.config = config
        self.tools = tools
        self.engines = EnginePool(self.get_engine)
        self._keys_shared = False
        self._recognisers: dict[str, Recogniser | None] = {}
        self._sounds: tuple[SoundscapeConfig, SoundLibrary] | None = None

    def get_engine(self, engine_id: str, *, language: str = "") -> SpeechEngine:
        """Return an engine that has been given its keys, but may still be unavailable.

        With a ``language``, only one that can read it.
        """
        if not self._keys_shared:
            self._share_speech_keys()
        return self.tools.get_engine(engine_id, language=language)

    @contextmanager
    def engine_for(self, project: Project) -> Iterator[SharedEngine]:
        """Borrow the project's speech engine, ready for use, and remember what 'auto' meant."""
        manifest = project.manifest()
        fitting = self.get_engine(self._engine_id(manifest), language=manifest.settings.language)
        with self.engines.use(fitting.info.id) as engine:
            status = engine.status()
            if not status.available:
                advice = f" {status.fix}" if status.fix else ""
                raise EngineUnavailableError(
                    f"{engine.info.name} cannot be used: {status.reason}{advice}"
                )
            if project.manifest().engine != engine.info.id:
                with project.changing() as changes:
                    changes.set(engine_in_use=engine.info.id)
            yield engine

    def _engine_id(self, manifest: Manifest) -> str:
        if manifest.settings.engine != "auto":
            return manifest.settings.engine
        return manifest.engine_in_use if self._usable(manifest.engine_in_use) else "auto"

    def _usable(self, engine_id: str) -> bool:
        if not engine_id:
            return False
        try:
            with self.engines.use(engine_id) as engine:
                return engine.status().available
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
            allow_download=config.allow_sound_download, user_folder=config.sound_folder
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

    def renew_speech_keys(self) -> None:
        """Make speech services use the keys that are stored now."""
        for engine_id in self._share_speech_keys():
            self.engines.forget(engine_id)

    def _share_speech_keys(self) -> list[str]:
        self._keys_shared = True
        remote = [e.id for e in self.tools.list_engines() if e.tier is EngineTier.REMOTE]
        for engine_id in remote:
            values = self.config.keys_of(engine_id)
            if engine_id == _SERVER_OF_YOUR_OWN and (url := self.config.load().speech_base_url):
                values["base_url"] = url
            self.tools.set_speech_keys(engine_id, values)
        return remote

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
