"""Casting on paper: fills in what the book left open, and says why."""

import zlib
from typing import TypeVar

from recitara.casting.profile import Profile, profile_of
from recitara.casting.temperament import GOOD_READER, infer_temperament
from recitara.casting.traits import infer_accent, infer_age, infer_gender
from recitara.casting.wording import describe
from recitara.domain.cast import Character, CharacterRole
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.voice import VoiceDesign

T = TypeVar("T")


def design_voice(character: Character) -> Character:
    """Fill in every voice attribute the book left open, saying why.

    Attributes that are documented or set by the user are kept. The rest is inferred from
    age, gender, traits and role, with a reason a reviewer can disagree with.
    """
    spread = _spread(character.id)
    design = _complete(character.design, profile_of(character), spread)
    phases = tuple(
        phase.model_copy(
            update={
                "design": _complete(
                    _inherit(phase.design, design),
                    profile_of(character, phase=phase.label),
                    spread,
                )
            }
        )
        for phase in character.phases
    )
    return character.model_copy(update={"design": design, "phases": phases})


def _complete(design: VoiceDesign, profile: Profile, spread: float) -> VoiceDesign:
    """Return ``design`` with every open attribute decided."""
    age = _decided(design.age) or infer_age(profile, spread)
    temperament = infer_temperament(profile, age.value, spread)
    if profile.role is CharacterRole.NARRATOR and temperament.timbre.confidence <= 0.2:
        temperament = GOOD_READER
    completed = design.model_copy(
        update={
            "gender": _decided(design.gender) or infer_gender(profile),
            "age": age,
            "pitch": _decided(design.pitch) or temperament.pitch,
            "pace": _decided(design.pace) or temperament.pace,
            "energy": _decided(design.energy) or temperament.energy,
            "timbre": _decided(design.timbre) or temperament.timbre,
            "accent": _decided(design.accent) or infer_accent(profile, design.accent),
        }
    )
    if completed.description:
        return completed
    return completed.model_copy(update={"description": describe(completed, profile)})


def _decided(attribute: Attributed[T]) -> Attributed[T] | None:
    return None if attribute.basis is Basis.DEFAULT else attribute


def _inherit(phase: VoiceDesign, usual: VoiceDesign) -> VoiceDesign:
    """Keep what does not change with the years: a person's gender and accent."""
    unchanged = {
        name: getattr(usual, name)
        for name in ("gender", "accent")
        if getattr(phase, name).basis is Basis.DEFAULT
    }
    return phase.model_copy(update=unchanged)


def _spread(character_id: str) -> float:
    """Return a number from -1 to 1 that is always the same for the same character."""
    return zlib.crc32(character_id.encode()) / 0xFFFFFFFF * 2 - 1
