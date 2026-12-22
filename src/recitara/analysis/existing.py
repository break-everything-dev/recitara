"""Brings what was just learnt into a cast that is already there.

The cast may come from an earlier book of the series or from an earlier run, and the user
may have worked on it. Nothing they decided is touched.
"""

from collections.abc import Iterable, Sequence

from recitara.domain.cast import Character, Trait, VoicePhase
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.voice import VoiceDesign

_WEIGHT = {Basis.DEFAULT: 0, Basis.INFERRED: 1, Basis.DOCUMENTED: 2, Basis.USER: 3}
_ATTRIBUTES = ("gender", "age", "pitch", "pace", "energy", "timbre", "accent")


def combine(existing: Sequence[Character], found: Iterable[Character]) -> tuple[Character, ...]:
    """Update everybody who is known, in place, and append everybody who is new."""
    updated = {character.id: character for character in existing}
    for character in found:
        old = updated.get(character.id)
        updated[character.id] = character if old is None else _update(old, character)
    return tuple(updated.values())


def _update(old: Character, new: Character) -> Character:
    names = dict.fromkeys((*old.aliases, new.name, *new.aliases))
    names.pop(old.name, None)
    is_decided = old.voice_locked or _has_user_choice(old.design)
    return old.model_copy(
        update={
            "aliases": tuple(names),
            "role": new.role,
            "summary": old.summary or new.summary,
            "traits": _traits(old.traits, new.traits),
            "design": old.design if old.voice_locked else _design(old, new, is_decided),
            "phases": _phases(old, new),
        }
    )


def _design(old: Character, new: Character, is_decided: bool) -> VoiceDesign:
    update: dict[str, object] = {}
    for name in _ATTRIBUTES:
        before: Attributed[object] = getattr(old.design, name)
        after: Attributed[object] = getattr(new.design, name)
        # Better knowledge replaces weaker or older; "nobody said" replaces nothing.
        if _WEIGHT[after.basis] >= max(_WEIGHT[before.basis], 1):
            update[name] = after
    if new.design.description and not (is_decided and old.design.description):
        update["description"] = new.design.description
    return old.design.model_copy(update=update)


def _phases(old: Character, new: Character) -> tuple[VoicePhase, ...]:
    set_by_user = any(_has_user_choice(phase.design) for phase in old.phases)
    if old.voice_locked or set_by_user or not new.phases:
        return old.phases
    return new.phases


def _has_user_choice(design: VoiceDesign) -> bool:
    return any(getattr(design, name).basis is Basis.USER for name in _ATTRIBUTES)


def _traits(old: Sequence[Trait], new: Sequence[Trait]) -> tuple[Trait, ...]:
    known = {(t.attribute, t.detail.value.lower()): t for t in (*new, *old)}
    ordered = dict.fromkeys((t.attribute, t.detail.value.lower()) for t in (*old, *new))
    return tuple(known[key] for key in ordered)
