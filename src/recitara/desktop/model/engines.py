"""How speech engines are presented."""

from collections.abc import Sequence
from typing import NamedTuple

from recitara.contract.services import EngineEntry
from recitara.domain.engine import EngineInfo, EngineTier


class Family(NamedTuple):
    """A kind of engine, with a heading and a sentence."""

    tier: EngineTier
    title: str
    about: str


FAMILIES = (
    Family(
        EngineTier.LOCAL,
        "On this computer",
        "Natural voices, free to use, and your book stays with you.",
    ),
    Family(
        EngineTier.REMOTE,
        "Online services",
        "The most expressive voices. The text is sent to the service, and it costs money.",
    ),
    Family(
        EngineTier.CLASSIC,
        "Classic computer voices",
        "They sound like machines but run on anything. Good for a quick check.",
    ),
)

_INSTALL = "recitara engines install"
"""The service names this command when it can install an engine by itself."""


def speed_of(info: EngineInfo) -> str:
    """Say how long recording takes, on a computer without a graphics card."""
    factor = info.realtime_factor
    if factor is None:
        return ""
    if factor < 0.2:
        return "Quick"
    return "Medium speed" if factor < 1.5 else "Slow without a graphics card"


def recommended_engine(engines: Sequence[EngineEntry]) -> EngineEntry | None:
    """Return the first: the service lists engines by merit, and one recommendation helps."""
    return engines[0] if engines else None


def engines_of(engines: Sequence[EngineEntry], tier: EngineTier) -> list[EngineEntry]:
    """Return a family, those that are ready first, otherwise in the service's order."""
    family = [e for e in engines if e.info.tier is tier]
    return sorted(family, key=lambda e: not e.status.available)


def automatic_engine(engines: Sequence[EngineEntry]) -> EngineEntry | None:
    """Return the engine "auto" stands for: the first one that is ready."""
    return next((e for e in engines if e.status.available), None)


def can_install(engine: EngineEntry) -> bool:
    """Whether a button can install it, without a terminal."""
    return not engine.status.available and engine.status.fix.removeprefix("Run: ").startswith(
        _INSTALL
    )
