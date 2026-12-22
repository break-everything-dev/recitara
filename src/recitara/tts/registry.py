"""Finds speech engines by id.

Engines are created on first use and kept, because loading a model takes seconds. Creating
one is cheap: models are loaded and processes started when the first line is spoken.
"""

from collections.abc import Callable
from functools import cache

from recitara.domain.engine import EngineInfo
from recitara.ports import EngineUnavailableError, NullProgress, Progress, SpeechEngine
from recitara.tts.base import Engine, Installable
from recitara.tts.chatterbox import ChatterboxEngine
from recitara.tts.elevenlabs import ElevenLabsEngine
from recitara.tts.espeak import EspeakEngine
from recitara.tts.flite import FliteEngine
from recitara.tts.gemini import GeminiEngine
from recitara.tts.kokoro import KokoroEngine
from recitara.tts.openai import OpenAIEngine
from recitara.tts.openai_compatible import OpenAICompatibleEngine
from recitara.tts.pico import PicoEngine
from recitara.tts.piper import PiperEngine
from recitara.tts.pocket import PocketEngine
from recitara.tts.qwen3 import Qwen3Engine
from recitara.tts.system import SystemEngine

_ENGINES: tuple[Callable[[], Engine], ...] = (
    KokoroEngine,
    PiperEngine,
    Qwen3Engine,
    PocketEngine,
    ChatterboxEngine,
    ElevenLabsEngine,
    GeminiEngine,
    OpenAIEngine,
    OpenAICompatibleEngine,
    SystemEngine,
    PicoEngine,
    FliteEngine,
    EspeakEngine,
)
"""In the order we recommend them."""

_AUTOMATIC = ("kokoro", "piper", "pocket", "system", "flite", "espeak")
"""What ``auto`` may choose, best first. Never an engine that costs money, one that needs a
graphics card to be bearable, or one with a single voice."""


def list_engines() -> list[EngineInfo]:
    """Every engine Recitara knows, installed or not, most recommended first."""
    return [engine.info for engine in _all().values()]


def get_engine(engine_id: str) -> SpeechEngine:
    """Return the engine, or the best available one for ``auto``.

    Raises ``EngineUnavailableError`` for unknown ids and when nothing is available.
    """
    if engine_id == "auto":
        return _best_available()
    return _find(engine_id)


def install_engine(engine_id: str, *, progress: Progress | None = None) -> None:
    """Install an engine's private environment and download its models."""
    engine = _find(engine_id)
    if isinstance(engine, Installable):
        engine.install(progress or NullProgress())
        return
    status = engine.status()
    if not status.available:
        raise EngineUnavailableError(
            f"Recitara cannot install {engine.info.name} for you. {status.fix}"
        )


def remove_engine(engine_id: str) -> None:
    """Delete what ``install_engine`` created."""
    engine = _find(engine_id)
    if not isinstance(engine, Installable):
        raise EngineUnavailableError(
            f"{engine.info.name} was not installed by Recitara, so there is nothing to remove."
        )
    engine.remove()


@cache
def _all() -> dict[str, Engine]:
    engines = [create() for create in _ENGINES]
    return {engine.info.id: engine for engine in engines}


def _find(engine_id: str) -> Engine:
    engine = _all().get(engine_id)
    if engine is None:
        raise EngineUnavailableError(
            f"There is no speech engine called {engine_id!r}. Known: {', '.join(_all())}."
        )
    return engine


def _best_available() -> Engine:
    for engine_id in _AUTOMATIC:
        if _find(engine_id).status().available:
            return _find(engine_id)
    fix = _find(_AUTOMATIC[0]).status().fix
    raise EngineUnavailableError(f"No speech engine is installed yet. Run: {fix}")
