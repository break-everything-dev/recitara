"""Finds speech engines by id."""

from recitara.domain.engine import EngineInfo
from recitara.ports import Progress, SpeechEngine


def list_engines() -> list[EngineInfo]:
    """Every engine Recitara knows, installed or not, most recommended first."""
    raise NotImplementedError


def get_engine(engine_id: str) -> SpeechEngine:
    """Return the engine, or the best available one for ``auto``.

    Raises ``EngineUnavailableError`` for unknown ids and when nothing is available.
    """
    raise NotImplementedError


def install_engine(engine_id: str, *, progress: Progress | None = None) -> None:
    """Install an engine's private environment and download its models."""
    raise NotImplementedError


def remove_engine(engine_id: str) -> None:
    """Delete what ``install_engine`` created."""
    raise NotImplementedError
