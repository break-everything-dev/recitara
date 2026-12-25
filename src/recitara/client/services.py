"""Speech engines, language models, settings, the catalogue and sounds."""

from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import unquote

from recitara.client.calls import Calls, Params, at
from recitara.contract.checkup import Finding
from recitara.contract.downloads import Download
from recitara.contract.jobs import Job
from recitara.contract.requests import QuitRequest, TryRequest
from recitara.contract.services import (
    CatalogueEntry,
    ConfigUpdate,
    ConfigView,
    EngineEntry,
    Health,
    ProviderEntry,
)
from recitara.domain.voice import VoiceCard


@dataclass(frozen=True, slots=True)
class SoundSample:
    """The beginning of a sound, and whom to thank for it."""

    title: str
    author: str
    licence: str
    source_url: str
    server: str
    """Where the file was downloaded from; empty if it was made here or is the user's own."""
    synthetic: bool
    wav: bytes


class ServiceCalls(Calls):
    """What is not about one project."""

    def health(self) -> Health:
        """Say which service this is, and whether ffmpeg was found."""
        return self._get(Health, at("health"))

    def checkup(self, *, ask: bool = False) -> list[Finding]:
        """Look whether everything is in place.

        ``ask`` allows to contact a language model on the internet to see whether it answers.
        """
        return self._get(list[Finding], at("checkup"), {"ask": ask})

    def quit(self, *, stop_work: bool = False) -> None:
        """End the service. Raises ``BusyError`` if there is work, unless that may stop, too."""
        self._ask("POST", at("quit"), body=QuitRequest(stop_work=stop_work))

    def engines(self) -> list[EngineEntry]:
        """List every speech engine and whether it can be used now."""
        return self._get(list[EngineEntry], at("engines"))

    def voices(self, engine: str, language: str = "en") -> list[VoiceCard]:
        """List the ready-made voices of an engine."""
        return self._get(list[VoiceCard], at("engines", engine, "voices"), {"language": language})

    def install_engine(self, engine: str) -> Job:
        """Start installing an engine that lives in its own environment."""
        return self._send("POST", Job, at("engines", engine, "install"))

    def downloads(self) -> list[Download]:
        """List what can be fetched in advance, and what of it is here already."""
        return self._get(list[Download], at("downloads"))

    def download(self, what: str) -> Job:
        """Start fetching one of these, or the voices of an engine."""
        return self._send("POST", Job, at("downloads", what))

    def remove_engine(self, engine: str) -> None:
        """Delete what the installation created."""
        self._ask("DELETE", at("engines", engine, "install"))

    def try_engine(self, engine: str, text: str) -> bytes:
        """Hear an ordinary voice of an engine say something: a WAV file."""
        return self._ask("POST", at("engines", engine, "try"), body=TryRequest(text=text)).content

    def providers(self) -> list[ProviderEntry]:
        """List the language model providers."""
        return self._get(list[ProviderEntry], at("llm", "providers"))

    def models(self, provider: str) -> list[str]:
        """Ask a provider which models it has right now."""
        return self._get(list[str], at("llm", "providers", provider, "models"))

    def config(self) -> ConfigView:
        """Return the user's defaults. Of keys only whether they are set."""
        return self._get(ConfigView, at("config"))

    def update_config(
        self,
        changes: Mapping[str, object],
        keys: Mapping[str, str] | None = None,
        *,
        keys_in_file: bool = False,
    ) -> ConfigView:
        """Change some defaults and keys. An empty key forgets it.

        ``keys_in_file`` agrees to a file where there is no credential store.
        """
        given = {**changes, "keys": dict(keys), "keys_in_file": keys_in_file} if keys else changes
        return self._send("PATCH", ConfigView, at("config"), ConfigUpdate.model_validate(given))

    def search_gutenberg(self, words: str) -> list[CatalogueEntry]:
        """Search the Project Gutenberg catalogue."""
        return self._get(list[CatalogueEntry], at("gutenberg", "search"), {"q": words})

    def sound(self, description: str, *, loop: bool = False) -> SoundSample:
        """Hear the sound a description leads to."""
        params: Params = {"description": description, "loop": loop}
        answer = self._ask("GET", at("sounds", "preview"), params=params)
        told = {name: unquote(value) for name, value in answer.headers.items()}
        return SoundSample(
            title=told["x-sound-title"],
            author=told["x-sound-author"],
            licence=told["x-sound-licence"],
            source_url=told["x-sound-source"],
            server=told.get("x-sound-server", ""),
            synthetic=told["x-sound-synthetic"] == "true",
            wav=answer.content,
        )
