"""What can be changed about a voice, attribute by attribute."""

from collections.abc import Callable
from typing import NamedTuple

from recitara.contract.wording.basis import chosen
from recitara.contract.wording.format import capitalise
from recitara.contract.wording.voices import (
    ATTRIBUTE_WORDS,
    ATTRIBUTES,
    VoiceAttribute,
    accent_word,
    basis_of,
    energy_word,
    pace_word,
    pitch_word,
)
from recitara.domain.evidence import Basis
from recitara.domain.voice import Gender, Timbre, VoiceDesign

LABELS: dict[VoiceAttribute, str] = {
    "gender": "Voice",
    "age": "Age",
    "pitch": "Pitch",
    "timbre": "Timbre",
    "pace": "Pace",
    "energy": "Energy",
    "accent": "Accent",
}

GENDERS = {
    Gender.FEMALE: "Woman or girl",
    Gender.MALE: "Man or boy",
    Gender.NEUTRAL: "Neither",
}

MAX_TIMBRES = 3
"""More than three words describe no voice at all."""

TIMBRES = (
    Timbre.WARM,
    Timbre.BRIGHT,
    Timbre.DARK,
    Timbre.SOFT,
    Timbre.SMOOTH,
    Timbre.CRISP,
    Timbre.THIN,
    Timbre.BREATHY,
    Timbre.NASAL,
    Timbre.HOLLOW,
    Timbre.CREAKY,
    Timbre.GRAVELLY,
    Timbre.BOOMING,
    Timbre.SHRILL,
)
"""From pleasant to less so."""


class Scale(NamedTuple):
    """An attribute that is an amount."""

    least: float
    most: float
    step: float
    low: str
    high: str
    words: Callable[[float], str]


SCALES: dict[str, Scale] = {
    "age": Scale(4, 95, 1, "Child", "Very old", lambda years: f"{round(years)} years"),
    "pitch": Scale(-1, 1, 0.1, "Low", "High", pitch_word),
    "pace": Scale(0.7, 1.4, 0.05, "Slow", "Quick", pace_word),
    "energy": Scale(0, 1, 0.05, "Listless", "Bursting", energy_word),
}

_ACCENTS = (
    "en-GB",
    "en-GB (Scottish)",
    "en-GB (Welsh)",
    "en-GB (northern)",
    "en-GB (rural)",
    "en-IE",
    "en-US",
    "en-US (southern)",
    "en-CA",
    "en-AU",
    "en-NZ",
    "en-ZA",
    "en-IN",
)


def accents(current: str) -> list[tuple[str, str]]:
    """Return the usual accents, and the one the character has if it is not among them."""
    tags = _ACCENTS if not current or current in _ACCENTS else (current, *_ACCENTS)
    return [("", "No particular accent"), *((tag, accent_word(tag)) for tag in tags)]


def summary_of(design: VoiceDesign, attribute: VoiceAttribute) -> str:
    """Return an attribute in words, or nothing if nobody has stated it."""
    if basis_of(design, attribute) is Basis.DEFAULT:
        return ""
    return capitalise(ATTRIBUTE_WORDS[attribute](design))


def changed_design(design: VoiceDesign, attribute: str, value: object) -> VoiceDesign:
    """Return the design with one attribute as the user wants it."""
    made: object
    if attribute == "gender":
        made = Gender(str(value))
    elif attribute == "timbre":
        assert isinstance(value, list | tuple)
        made = tuple(Timbre(word) for word in value)
    elif attribute == "accent":
        made = str(value)
    else:
        assert isinstance(value, int | float)
        made = round(value) if attribute == "age" else _on_scale(SCALES[attribute], value)
    assert attribute in ATTRIBUTES
    return design.model_copy(update={attribute: chosen(made)})


def _on_scale(scale: Scale, value: float) -> float:
    """Take away the dust of adding steps: 0.30000000000000004."""
    return round(min(scale.most, max(scale.least, value)), 4)


def toggled(timbres: tuple[Timbre, ...], timbre: Timbre) -> tuple[Timbre, ...]:
    """Add a word to those that describe a voice, or take it away. A fourth is not added."""
    if timbre in timbres:
        return tuple(t for t in timbres if t is not timbre)
    return (*timbres, timbre)[:MAX_TIMBRES]
