"""Finds speech engines by id.

Engines are created on first use and kept, because loading a model takes seconds. Creating
one is cheap: models are loaded and processes started when the first line is spoken.
"""

from collections.abc import Callable
from functools import cache

from recitara.domain.engine import EngineInfo
from recitara.domain.languages import language_name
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
from recitara.tts.piper import PiperEngine, PiperLargeCastEngine
from recitara.tts.pocket import PocketEngine
from recitara.tts.qwen3 import Qwen3Engine
from recitara.tts.system import SystemEngine

_ENGINES: tuple[Callable[[], Engine], ...] = (
    KokoroEngine,
    PiperEngine,
    Qwen3Engine,
    PocketEngine,
    ChatterboxEngine,
    PiperLargeCastEngine,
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


def list_engines() -> list[EngineInfo]:
    """Every engine for this operating system, installed or not, most recommended first."""
    return [engine.info for engine in _all().values() if engine.runs_here()]


def get_engine(engine_id: str, *, language: str = "") -> SpeechEngine:
    """Return the engine, or the best available one for ``auto``.

    Give the ``language`` of the book to be sure that the engine can read it. Raises
    ``EngineUnavailableError`` for unknown ids, when nothing is available, and when the
    engine does not speak the language; the message then names those that do.
    """
    if engine_id == "auto":
        return _best_available(language)
    engine = _find(engine_id)
    if language and not engine.info.capabilities.speaks(language):
        raise EngineUnavailableError(
            f"{engine.info.name} cannot read {language_name(language)}. {_who_reads(language)}"
        )
    return engine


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


def _best_available(language: str) -> Engine:
    able = [
        engine
        for engine in _all().values()
        if engine.info.automatic and engine.info.capabilities.speaks(language or "en")
    ]
    if not able:
        raise EngineUnavailableError(_who_reads(language))
    # A better engine that only lacks its files comes before a worse one that has them, or
    # everybody's first audiobook would be read by the robot that came with their system.
    # Voices for one's own ears only are for when there is nothing else: most people will not
    # expect that they may not give their audiobook to anybody.
    able.sort(key=lambda engine: engine.info.private_use)
    ready = next((engine for engine in able if engine.status().is_at_hand), None)
    if ready is None:
        fix = able[0].status().fix
        raise EngineUnavailableError(f"No suitable speech engine is installed yet. Run: {fix}")
    return ready


def _who_reads(language: str) -> str:
    """Name the engines that can read a language, those that are ready first."""
    able = [
        (not engine.status().available, engine.info.name)
        for engine in _all().values()
        if engine.runs_here()
        # An empty list means "depends on the server", which is no recommendation.
        and engine.info.capabilities.languages
        and engine.info.capabilities.speaks(language)
    ]
    if not able:
        return f"No speech engine we know reads {language_name(language)}."
    names = [name if missing else f"{name} (ready to use)" for missing, name in sorted(able)]
    return f"These can: {', '.join(names)}."
