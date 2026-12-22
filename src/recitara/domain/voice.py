"""Voices, described without reference to any speech engine.

``VoiceDesign`` is what a casting director would write down. Each engine turns it into
an ``EngineVoice``: the concrete, reproducible settings that engine needs.
"""

from enum import StrEnum

from pydantic import Field, JsonValue

from recitara.domain.base import Model
from recitara.domain.evidence import Attributed


class Gender(StrEnum):
    """Perceived gender of a voice."""

    FEMALE = "female"
    MALE = "male"
    NEUTRAL = "neutral"


class Timbre(StrEnum):
    """Closed vocabulary, so every engine can map every word of it."""

    WARM = "warm"
    BRIGHT = "bright"
    DARK = "dark"
    GRAVELLY = "gravelly"
    BREATHY = "breathy"
    NASAL = "nasal"
    THIN = "thin"
    BOOMING = "booming"
    CRISP = "crisp"
    SOFT = "soft"
    SMOOTH = "smooth"
    SHRILL = "shrill"
    HOLLOW = "hollow"
    CREAKY = "creaky"


class VoiceDesign(Model):
    """How a character sounds. Every attribute carries its own provenance."""

    gender: Attributed[Gender] = Field(default_factory=lambda: Attributed(value=Gender.NEUTRAL))
    age: Attributed[int] = Field(default_factory=lambda: Attributed(value=35))
    pitch: Attributed[float] = Field(
        default_factory=lambda: Attributed(value=0.0),
        description="-1 (very low) to 1 (very high) for someone of this age and gender",
    )
    pace: Attributed[float] = Field(
        default_factory=lambda: Attributed(value=1.0),
        description="Speaking rate as a multiple of an ordinary rate, 0.7 to 1.4",
    )
    energy: Attributed[float] = Field(
        default_factory=lambda: Attributed(value=0.5),
        description="0 (listless) to 1 (bursting)",
    )
    timbre: Attributed[tuple[Timbre, ...]] = Field(default_factory=lambda: Attributed(value=()))
    accent: Attributed[str] = Field(
        default_factory=lambda: Attributed(value=""),
        description="BCP 47 tag such as en-GB, optionally with a note: 'en-GB (rural)'",
    )
    description: str = Field(
        default="",
        description="One or two sentences a casting director would write; used by engines "
        "that accept natural-language voice descriptions",
    )


class VoiceShaping(Model):
    """Signal processing applied after synthesis, for what an engine cannot do itself."""

    pitch_semitones: float = Field(default=0.0, ge=-12, le=12)
    formant_semitones: float = Field(
        default=0.0, ge=-8, le=8, description="Positive sounds smaller/younger"
    )
    tempo: float = Field(default=1.0, ge=0.5, le=2.0)
    roughness: float = Field(default=0.0, ge=0, le=1)
    breathiness: float = Field(default=0.0, ge=0, le=1)
    tremor: float = Field(default=0.0, ge=0, le=1, description="Unsteadiness of old age")


class EngineVoice(Model):
    """One engine's concrete voice. Same value in, same voice out."""

    engine: str
    params: dict[str, JsonValue] = Field(
        description="Engine-specific, e.g. a blend of base voices or a cloud voice id"
    )
    shaping: VoiceShaping = VoiceShaping()
    label: str = Field(default="", description="Shown to humans, e.g. 'George 70 % + Lewis 30 %'")


class VoiceCard(Model):
    """A ready-made voice that an engine offers."""

    id: str
    name: str
    gender: Gender
    age: int = Field(description="Perceived age in years")
    accent: str = ""
    pitch_hz: float | None = Field(default=None, description="Measured median pitch")
    timbre: tuple[Timbre, ...] = ()
    quality: float = Field(default=0.5, ge=0, le=1)
    tags: tuple[str, ...] = ()
