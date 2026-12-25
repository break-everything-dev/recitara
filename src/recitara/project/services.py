"""The outside services: speech engines, language models, sounds, and their settings."""

from collections.abc import Mapping, Sequence

from recitara.contract.downloads import Download
from recitara.contract.errors import InvalidChangeError, NotFoundError
from recitara.contract.services import (
    NO_MODEL,
    ConfigView,
    EngineEntry,
    Preferences,
    ProviderEntry,
)
from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineStatus, EngineTier
from recitara.domain.evidence import Attributed
from recitara.domain.voice import Gender, VoiceCard, VoiceDesign
from recitara.internet import host_of, is_here
from recitara.llm import LanguageModelConfig, ProviderInfo
from recitara.ports import EngineUnavailableError, Progress, SoundAsset, SpeechRequest
from recitara.project.config import UserConfig
from recitara.project.workspace import Workspace


class Services:
    """Use cases that are not about one project."""

    def __init__(self, workspace: Workspace) -> None:
        self._ws = workspace

    # --- Speech engines ----------------------------------------------------------------

    def engines(self) -> list[EngineEntry]:
        """Return every speech engine with its state."""
        return [
            EngineEntry(info=info, status=self._status(info.id))
            for info in self._ws.tools.list_engines()
        ]

    def _status(self, engine_id: str) -> EngineStatus:
        try:
            return self._ws.get_engine(engine_id).status()
        except EngineUnavailableError as error:
            return EngineStatus(available=False, reason=str(error))

    def voices(self, engine_id: str, language: str = "en") -> Sequence[VoiceCard]:
        """Return the ready-made voices of an engine."""
        self._require_engine(engine_id)
        with self._ws.borrow(engine_id) as engine:
            return engine.voices(language)

    def install_engine(self, engine_id: str, progress: Progress | None = None) -> None:
        """Install an engine that lives in its own environment."""
        self._require_engine(engine_id)
        self._ws.tools.install_engine(engine_id, progress=progress)
        self._ws.engines.forget(engine_id)

    def remove_engine(self, engine_id: str) -> None:
        """Delete what the installation created."""
        self._require_engine(engine_id)
        self._ws.engines.forget(engine_id)
        self._ws.tools.remove_engine(engine_id)

    def try_engine(self, engine_id: str, text: str) -> AudioClip:
        """Say a sentence with an engine's first choice for an ordinary voice."""
        with self._ws.borrow(engine_id) as engine:
            design = VoiceDesign(gender=Attributed(value=Gender.FEMALE))
            return engine.synthesise(SpeechRequest(text=text, voice=engine.cast_voice(design)))

    def _require_engine(self, engine_id: str) -> None:
        if engine_id not in {info.id for info in self._ws.tools.list_engines()}:
            raise NotFoundError(f"There is no speech engine “{engine_id}”.")

    def recogniser_name(self) -> str:
        """Return what checks the recordings, or ``""`` if nothing is installed."""
        recogniser = self._ws.recogniser()
        return recogniser.name if recogniser else ""

    def listening_model(self) -> Download | None:
        """Describe the model that checks English books, or ``None`` if nothing is installed."""
        return self._ws.tools.listening_model()

    # --- Language models ---------------------------------------------------------------

    def providers(self) -> list[ProviderEntry]:
        """Return every language model provider."""
        config = self._ws.config.load()
        return [
            ProviderEntry(
                id=info.id,
                name=info.name,
                models=info.suggested_models,
                default_model=info.default_model,
                configured=not info.needs_key or self._ws.config.has_key(info.id),
                needs_key=info.needs_key,
                base_url=_address(info, config),
                note=info.note,
                text_goes_to=_who_gets_the_text(_address(info, config)),
            )
            for info in self._ws.tools.list_providers()
        ]

    def models(self, provider_id: str) -> list[str]:
        """Ask a provider which models it has right now. Contacts the service."""
        config = self._ws.config.load()
        info = next((p for p in self._ws.tools.list_providers() if p.id == provider_id), None)
        if info is None:
            raise NotFoundError(f"There is no language model provider “{provider_id}”.")
        return self._ws.tools.list_models(
            LanguageModelConfig(
                provider=info.id,
                base_url=_address(info, config),
                api_key=self._ws.config.key(info.id),
                timeout_s=10,
            )
        )

    def model_host(self, provider_id: str) -> str:
        """Return who gets the text if this provider reads; empty if it stays on this computer."""
        config = self._ws.config.load()
        found = next((p for p in self._ws.tools.list_providers() if p.id == provider_id), None)
        return _who_gets_the_text(_address(found, config)) if found else ""

    # --- Configuration -----------------------------------------------------------------

    def config(self) -> ConfigView:
        """Return the user's defaults, and which keys are set."""
        chosen = self._ws.config.load().model_dump(include=set(Preferences.model_fields))
        services = [
            *(p.id for p in self._ws.tools.list_providers() if p.needs_key),
            *(e.id for e in self._ws.tools.list_engines() if e.tier is EngineTier.REMOTE),
        ]
        return ConfigView(
            **chosen,
            keys=self._ws.config.known_keys(services),
            key_store=self._ws.config.key_store,
            keys_to_move=self._ws.config.keys_to_move(),
        )

    def update_config(
        self,
        changes: Mapping[str, object],
        keys: Mapping[str, str] | None = None,
        *,
        keys_in_file: bool = False,
    ) -> ConfigView:
        """Change some of the defaults and store or forget keys.

        ``keys_in_file`` agrees to a file where there is no credential store.
        """
        current = self._ws.config.load().model_dump(include=set(Preferences.model_fields))
        chosen = Preferences.model_validate({**current, **changes})
        providers = {NO_MODEL, *(p.id for p in self._ws.tools.list_providers())}
        if chosen.llm_provider not in providers:
            raise InvalidChangeError(
                f"There is no language model provider “{chosen.llm_provider}”. "
                f"Choose from: {', '.join(sorted(providers))}."
            )
        if chosen.engine != "auto":
            self._require_engine(chosen.engine)
        self._ws.config.update(chosen, keys, keys_in_file=keys_in_file)
        return self.config()

    # --- Sounds ------------------------------------------------------------------------

    def sound(self, description: str, *, loop: bool) -> SoundAsset:
        """Find the sound the library would use for a description."""
        found = self._ws.sounds().find(description, loop=loop)
        if found is None:
            raise NotFoundError(f"No sound fits “{description}”.")
        return found


def _who_gets_the_text(address: str) -> str:
    # What goes by hand has a folder for an address, or none.
    return "" if not address or is_here(address) else host_of(address)


def _address(info: ProviderInfo, config: UserConfig) -> str:
    own = config.llm_base_url if config.llm_provider == info.id else ""
    return own or info.base_url
