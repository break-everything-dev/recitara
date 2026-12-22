"""How one particular line is spoken."""

from enum import StrEnum

from pydantic import Field

from recitara.domain.base import Model
from recitara.domain.evidence import Basis, Evidence


class Emotion(StrEnum):
    """Closed vocabulary, so every engine can map every word of it."""

    NEUTRAL = "neutral"
    HAPPY = "happy"
    SAD = "sad"
    ANGRY = "angry"
    AFRAID = "afraid"
    SURPRISED = "surprised"
    DISGUSTED = "disgusted"
    TENDER = "tender"
    AMUSED = "amused"
    SOLEMN = "solemn"
    TENSE = "tense"
    PLEADING = "pleading"
    SARCASTIC = "sarcastic"


class Loudness(StrEnum):
    """Vocal effort, not playback level."""

    WHISPER = "whisper"
    SOFT = "soft"
    NORMAL = "normal"
    LOUD = "loud"
    SHOUT = "shout"


class Vocalisation(StrEnum):
    """Audible states the author describes. They colour the line, never add words."""

    PANTING = "panting"
    LAUGHING = "laughing"
    SOBBING = "sobbing"
    SIGHING = "sighing"
    TREMBLING = "trembling"
    YAWNING = "yawning"
    COUGHING = "coughing"
    HOARSE = "hoarse"
    MUFFLED = "muffled"


class Delivery(Model):
    """Direction for a single line."""

    emotion: Emotion = Emotion.NEUTRAL
    intensity: float = Field(default=0.5, ge=0, le=1)
    loudness: Loudness = Loudness.NORMAL
    pace: float = Field(default=1.0, ge=0.6, le=1.6, description="Relative to the voice's own pace")
    vocalisations: tuple[Vocalisation, ...] = ()
    note: str = Field(default="", description="Free direction for engines that can follow it")
    basis: Basis = Basis.DEFAULT
    evidence: tuple[Evidence, ...] = ()
