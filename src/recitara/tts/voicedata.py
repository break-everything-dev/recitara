"""Loads the measured voice tables in ``tts/data``. See ``scripts/measure_voices.py``."""

import json
from dataclasses import dataclass
from functools import cache
from importlib import resources

from recitara.domain.voice import VoiceCard


@dataclass(frozen=True, slots=True)
class MeasuredVoice:
    """A voice card plus what only the engine needs to know."""

    card: VoiceCard
    pace: float = 1.0
    """How fast this voice talks when left alone; 1.0 is an ordinary reading pace."""


@cache
def load_voices(table: str) -> tuple[MeasuredVoice, ...]:
    """Return the voices of ``data/<table>.json``, best first."""
    source = resources.files("recitara.tts").joinpath("data", f"{table}.json")
    entries = json.loads(source.read_text(encoding="utf-8"))["voices"]
    return tuple(
        MeasuredVoice(card=VoiceCard.model_validate(entry), pace=pace)
        for entry in entries
        for pace in (entry.pop("pace", 1.0),)
    )
