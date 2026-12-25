"""How speech engines are presented."""

import re
from collections.abc import Sequence
from typing import NamedTuple

from recitara.contract.services import EngineEntry
from recitara.contract.wording.format import join, size
from recitara.domain.engine import EngineInfo, EngineTier

AUTOMATIC = "auto"
"""Stands for whichever engine is best among those that are ready."""

OWN_SERVER = "openai-compatible"
"""The engine that is a server of the user's own. It needs an address and not a key."""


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
    return sorted(family, key=lambda e: not e.status.is_at_hand)


def automatic_engine(engines: Sequence[EngineEntry], language: str = "") -> EngineEntry | None:
    """Return the engine "auto" stands for: the first that is ready and reads the language."""
    able = [e for e in engines if e.info.automatic and reads(e.info, language)]
    able.sort(key=lambda e: e.info.private_use)
    return next((e for e in able if e.status.is_at_hand), None)


def reads(info: EngineInfo, language: str) -> bool:
    """Whether an engine can read a book in a language; without one, whether it can read."""
    return not language or info.capabilities.speaks(language)


def badges_of(info: EngineInfo) -> list[str]:
    """Return what to know at a glance."""
    speed = "Needs a graphics card" if info.needs_gpu else speed_of(info)
    private = "For private listening" if info.private_use else ""
    return [badge for badge in ("Tested" if info.tested else "", speed, private) if badge]


def needs_of(info: EngineInfo) -> str:
    """Say what an engine needs, for a line that begins with "Needs"."""
    if info.id == OWN_SERVER:
        return "the address of a server, on this computer or elsewhere"
    if info.tier is EngineTier.REMOTE:
        return f"a key of the service. The text of the book is sent to {join(info.hosts)}"
    space = f"{size(info.download_mb * 1_000_000)} on the disk" if info.download_mb else ""
    card = "a graphics card to be quick enough" if info.needs_gpu else ""
    needs = join([need for need in (space, card) if need]) or "nothing more"
    return f"{needs}. Downloaded from {join(info.hosts)}" if space and info.hosts else needs


def install_label(info: EngineInfo) -> str:
    """Return "Install Kokoro, 354 MB"."""
    amount = f", {size(info.download_mb * 1_000_000)}" if info.download_mb else ""
    return f"Install {info.name}{amount}"


def obstacle(engine: EngineEntry, language: str = "") -> str:
    """Say why an engine cannot be used now and what to do, or nothing if it can.

    Installing and keys have buttons of their own, so those are not explained here.
    """
    info, status = engine.info, engine.status
    if not reads(info, language):
        return "It cannot read the language of this book."
    if status.is_at_hand:
        return ""
    if status.can_install or info.tier is EngineTier.REMOTE:
        return status.reason
    return f"{status.reason} {status.fix}".strip()


def key_page(engine: EngineEntry) -> str:
    """Return the address where a key can be had, or nothing."""
    if engine.info.tier is not EngineTier.REMOTE or engine.info.id == OWN_SERVER:
        return ""
    found = re.search(r"https?://[^\s,]+", engine.status.fix)
    return found[0] if found else ""
