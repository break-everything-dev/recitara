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
    """Update everybody who is known, in place, and append everybody who is new.

    If two of ``found`` have the same id, the user has joined them. The first one tells how
    they sound; the second one only adds what they are called and what the book says.
    """
    updated = {character.id: character for character in existing}
    met: set[str] = set()
    for character in found:
        old = updated.get(character.id)
        if old is None:
            updated[character.id] = character
        elif character.id in met:
            updated[character.id] = old.model_copy(update=_facts(old, character))
        else:
            updated[character.id] = _update(old, character)
        met.add(character.id)
    return tuple(updated.values())


def _update(old: Character, new: Character) -> Character:
    is_decided = old.voice_locked or _has_user_choice(old.design)
    return old.model_copy(
        update={
            **_facts(old, new),
            "role": new.role,
            "design": old.design if old.voice_locked else _design(old, new, is_decided),
            "phases": _phases(old, new),
        }
    )


def _facts(old: Character, new: Character) -> dict[str, object]:
    names = dict.fromkeys((*old.aliases, new.name, *new.aliases))
    names.pop(old.name, None)
    return {
        "aliases": tuple(names),
        "summary": old.summary or new.summary,
        "traits": _traits(old.traits, new.traits),
    }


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
    """The stages of life just found, unless the user has had a hand in the old ones."""
    decided = old.phases_edited or any(_has_user_choice(phase.design) for phase in old.phases)
    if old.voice_locked or decided or not new.phases:
        return old.phases
    return tuple(_with_its_voice(phase, old.phases) for phase in new.phases)


def _with_its_voice(phase: VoicePhase, earlier: Sequence[VoicePhase]) -> VoicePhase:
    """A stage that was there before and still sounds the same keeps its voice."""
    for twin in earlier:
        same_place = (twin.chapter, twin.paragraph) == (phase.chapter, phase.paragraph)
        if same_place and _sound_alike(twin.design, phase.design):
            return twin.model_copy(update={"label": phase.label, "glide": phase.glide})
    return phase


def _sound_alike(cast: VoiceDesign, found: VoiceDesign) -> bool:
    """Whether everything found is still so; casting may have filled in the rest."""
    values = ((getattr(cast, name), getattr(found, name)) for name in _ATTRIBUTES)
    return all(new.basis is Basis.DEFAULT or old.value == new.value for old, new in values)


def _has_user_choice(design: VoiceDesign) -> bool:
    return any(getattr(design, name).basis is Basis.USER for name in _ATTRIBUTES)


def _traits(old: Sequence[Trait], new: Sequence[Trait]) -> tuple[Trait, ...]:
    known = {(t.attribute, t.detail.value.lower()): t for t in (*new, *old)}
    ordered = dict.fromkeys((t.attribute, t.detail.value.lower()) for t in (*old, *new))
    return tuple(known[key] for key in ordered)
