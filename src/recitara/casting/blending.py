"""Voices between two voices.

Engines are free in what they put into ``EngineVoice.params``, with one convention: a
``blend`` is a mapping from the names of base voices to weights. Such voices can be mixed;
for anything else the only choice is one or the other.
"""

from collections.abc import Mapping

from pydantic import JsonValue

from recitara.domain.voice import EngineVoice, VoiceShaping


def between(first: EngineVoice, second: EngineVoice, share: float) -> EngineVoice:
    """Return the voice ``share`` of the way from ``first`` (0) to ``second`` (1).

    Pitch, tempo and other shaping move steadily. So do a blend of base voices and any other
    parameter that is a fraction, such as a speed. What cannot be mixed, such as a cloned
    recording or the number of a speaker, changes over at the midpoint.
    """
    if share <= 0 or first == second:
        return first
    if share >= 1:
        return second
    nearer = first if share < 0.5 else second
    params = dict(nearer.params)
    for name, value in first.params.items():
        goal = second.params.get(name)
        if isinstance(value, float) and isinstance(goal, float):
            params[name] = round((1 - share) * value + share * goal, 4)
    if (one := blend_of(first)) and (other := blend_of(second)):
        params["blend"] = mix(one, other, share)
    shaping = VoiceShaping(
        **{
            name: round((1 - share) * getattr(first.shaping, name) + share * value, 4)
            for name, value in second.shaping
        }
    )
    return nearer.model_copy(update={"params": params, "shaping": shaping})


def blend_of(voice: EngineVoice) -> dict[str, float] | None:
    """Return the base voices and their weights, or ``None`` if the voice is no blend."""
    blend = voice.params.get("blend")
    if not isinstance(blend, dict) or not blend:
        return None
    weights = {
        name: float(weight)
        for name, weight in blend.items()
        if isinstance(weight, int | float) and not isinstance(weight, bool)
    }
    return weights if len(weights) == len(blend) else None


def mix(one: Mapping[str, float], other: Mapping[str, float], share: float) -> JsonValue:
    """Return the weighted union of two blends. Weights keep their sum."""
    names = [*one, *(name for name in other if name not in one)]
    weights = {
        name: round((1 - share) * one.get(name, 0.0) + share * other.get(name, 0.0), 4)
        for name in names
    }
    return {name: weight for name, weight in weights.items() if weight > 0}
