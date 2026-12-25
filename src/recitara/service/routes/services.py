"""Speech engines, language models, configuration, catalogue and sounds."""

from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Query, Response

from recitara.contract.downloads import Download
from recitara.contract.jobs import Job, JobKind
from recitara.contract.requests import TryRequest
from recitara.contract.services import (
    CatalogueEntry,
    ConfigUpdate,
    ConfigView,
    EngineEntry,
    ProviderEntry,
)
from recitara.domain.clip import AudioClip
from recitara.domain.voice import VoiceCard
from recitara.project.listening import to_wav
from recitara.service.deps import RunnerDep, StudioDep, media, wav

router = APIRouter(tags=["services"])

_PREVIEW_S = 15


@router.get("/engines")
def list_engines(studio: StudioDep) -> list[EngineEntry]:
    """List every speech engine and whether it can be used now."""
    return studio.services.engines()


@router.get("/engines/{engine}/voices")
def list_voices(studio: StudioDep, engine: str, language: str = "en") -> list[VoiceCard]:
    """List the ready-made voices of an engine."""
    return list(studio.services.voices(engine, language))


@router.post("/engines/{engine}/install", status_code=202)
def install_engine(studio: StudioDep, runner: RunnerDep, engine: str) -> Job:
    """Install an engine that lives in its own environment."""
    return runner.submit(
        JobKind.INSTALL_ENGINE,
        engine,
        lambda progress: studio.services.install_engine(engine, progress),
    )


@router.get("/downloads")
def list_downloads(studio: StudioDep) -> list[Download]:
    """List what can be fetched from the internet in advance, and what of it is here."""
    return studio.downloads.in_advance()


@router.post("/downloads/{what}", status_code=202)
def start_download(studio: StudioDep, runner: RunnerDep, what: str) -> Job:
    """Fetch one of these: `listening`, `sounds`, `catalogue`, `voices`, or an engine."""
    if engine := studio.downloads.engine_meant(what):
        return install_engine(studio, runner, engine)
    studio.downloads.require(what)
    return runner.submit(
        JobKind.DOWNLOAD, what, lambda progress: studio.downloads.fetch(what, progress)
    )


@router.delete("/engines/{engine}/install", status_code=204)
def remove_engine(studio: StudioDep, engine: str) -> None:
    """Delete what the installation of an engine created."""
    studio.services.remove_engine(engine)


@router.post("/engines/{engine}/try", response_class=Response, responses=media("audio/wav"))
def try_engine(studio: StudioDep, engine: str, request: TryRequest) -> Response:
    """Hear an engine's first choice for an ordinary voice say something."""
    return wav(to_wav(studio.services.try_engine(engine, request.text)))


@router.get("/llm/providers")
def list_providers(studio: StudioDep) -> list[ProviderEntry]:
    """List the language model providers."""
    return studio.services.providers()


@router.get("/llm/providers/{provider}/models")
def list_models(studio: StudioDep, provider: str) -> list[str]:
    """Ask a provider which models it has. Also a way to test the address and the key."""
    return studio.services.models(provider)


@router.get("/config")
def get_config(studio: StudioDep) -> ConfigView:
    """Return the user's defaults. Of keys only whether they are set."""
    return studio.services.config()


@router.patch("/config")
def update_config(studio: StudioDep, update: ConfigUpdate) -> ConfigView:
    """Change defaults and keys."""
    about_keys = {"keys", "keys_in_file", "key_store", "keys_to_move"}
    changes = update.model_dump(exclude_unset=True, exclude=about_keys)
    return studio.services.update_config(changes, update.keys, keys_in_file=update.keys_in_file)


@router.get("/gutenberg/search")
def search_gutenberg(
    studio: StudioDep, q: Annotated[str, Query(min_length=2, max_length=200)]
) -> list[CatalogueEntry]:
    """Search the Project Gutenberg catalogue."""
    return studio.intake.search_gutenberg(q)


@router.get("/sounds/preview", response_class=Response, responses=media("audio/wav"))
def preview_sound(
    studio: StudioDep,
    description: Annotated[str, Query(min_length=2, max_length=200)],
    loop: bool = False,
) -> Response:
    """Return the sound a description leads to.

    Where it comes from is in the headers `X-Sound-Title`, `-Author`, `-Licence`, `-Source`, the
    page that states the licence, and `-Server`, where the file was downloaded from, all
    percent-encoded, and `-Synthetic` (`true` or `false`).
    """
    asset = studio.services.sound(description, loop=loop)
    rate = asset.clip.sample_rate
    start = AudioClip(asset.clip.samples[: _PREVIEW_S * rate], rate)
    answer = wav(to_wav(start))
    answer.headers.update(
        {
            "X-Sound-Title": quote(asset.title),
            "X-Sound-Author": quote(asset.author),
            "X-Sound-Licence": quote(asset.licence),
            "X-Sound-Source": quote(asset.source_url, safe=":/?&=%"),
            "X-Sound-Server": quote(asset.server),
            "X-Sound-Synthetic": str(asset.synthetic).lower(),
        }
    )
    return answer
