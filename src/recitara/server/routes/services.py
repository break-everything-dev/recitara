"""Health, speech engines, language models, configuration, catalogue and sounds."""

from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Query, Response

from recitara import __version__
from recitara.domain.clip import AudioClip
from recitara.domain.voice import VoiceCard
from recitara.project import ffmpeg
from recitara.project.adapters import CatalogueEntry
from recitara.project.jobs import Job, JobKind
from recitara.project.listening import to_wav
from recitara.project.services import ConfigView, EngineEntry, ProviderEntry
from recitara.server.deps import RunnerDep, StudioDep, media
from recitara.server.schemas import ConfigUpdate, Health

router = APIRouter(tags=["services"])

_PREVIEW_S = 15


@router.get("/health")
def get_health() -> Health:
    """Say which version is running and whether ffmpeg was found."""
    advice = ffmpeg.missing()
    return Health(version=__version__, ffmpeg=not advice, ffmpeg_help=advice)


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


@router.put("/config")
def update_config(studio: StudioDep, update: ConfigUpdate) -> ConfigView:
    """Change defaults and keys."""
    changes = update.model_dump(exclude_unset=True, exclude={"keys"})
    return studio.services.update_config(changes, update.keys)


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

    Where it comes from is in the headers `X-Sound-Title`, `-Author`, `-Licence`, `-Source`
    (percent-encoded) and `-Synthetic` (`true` or `false`).
    """
    asset = studio.services.sound(description, loop=loop)
    rate = asset.clip.sample_rate
    start = AudioClip(asset.clip.samples[: _PREVIEW_S * rate], rate)
    headers = {
        "X-Sound-Title": quote(asset.title),
        "X-Sound-Author": quote(asset.author),
        "X-Sound-Licence": quote(asset.licence),
        "X-Sound-Source": quote(asset.source_url, safe=":/?&=%"),
        "X-Sound-Synthetic": str(asset.synthetic).lower(),
    }
    return Response(to_wav(start), media_type="audio/wav", headers=headers)
