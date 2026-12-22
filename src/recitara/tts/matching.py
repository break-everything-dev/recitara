"""Casting: finds the voice that fits a design and has not been heard yet.

Works on voice cards, so it is the same for every engine. An engine offers candidates (a
ready-made voice, or a blend of several), this module scores them, and what the best one
still lacks is described as ``VoiceShaping`` (see ``residual``).
"""

import math
import random
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from recitara.domain.voice import Gender, Timbre, VoiceCard, VoiceDesign
from recitara.tts.residual import ADULT_AGE, pitch_of, semitones, target_pitch_hz

_WRONG_GENDER = 12.0
_VOICE_BREAKS = 13
"""Up to this age boys sound like girls, so women play them, as they do in animation films."""
_AGE_PER_DECADE = 1.0
_MOST_DECADES = 4.0
_WRONG_REGION = 4.5
"""More than any gap in age: an old lord can be aged by shaping, but not made British."""
_WRONG_LOCALITY = 0.8
"""A Scottish voice for somebody who is merely British, or the other way round."""
_WRONG_LANGUAGE = 6.0
_PITCH_PER_SEMITONE = 0.35
_MISSING_TIMBRE = 0.8
_OPPOSITE_TIMBRE = 1.2
_UNASKED_TIMBRE = 1.2
"""For a whisperer or a croaker who was not called for."""
_POOR_QUALITY = 7.0
_ALREADY_HEARD = 7.0
_LUCK = 0.25
"""Lets another seed offer another voice when several fit about equally well."""

_OPPOSITES = {
    Timbre.BRIGHT: Timbre.DARK,
    Timbre.WARM: Timbre.THIN,
    Timbre.SMOOTH: Timbre.GRAVELLY,
    Timbre.BOOMING: Timbre.THIN,
    Timbre.SOFT: Timbre.SHRILL,
    Timbre.CRISP: Timbre.BREATHY,
}
_MARKED = {
    Timbre.BREATHY,
    Timbre.GRAVELLY,
    Timbre.CREAKY,
    Timbre.NASAL,
    Timbre.SHRILL,
    Timbre.HOLLOW,
}
_CLASHES = {frozenset(pair) for pair in _OPPOSITES.items()}


@dataclass(frozen=True, slots=True)
class Candidate:
    """Something an engine can speak with: voices and their shares, and how it sounds."""

    parts: Mapping[str, float]
    card: VoiceCard


@dataclass(frozen=True, slots=True)
class HeardVoice:
    """A voice that is already in the cast."""

    parts: Mapping[str, float]
    pitch_hz: float | None = None
    """After shaping."""


def singles(cards: Iterable[VoiceCard]) -> list[Candidate]:
    """Every card on its own, for engines that cannot blend."""
    return [Candidate({card.id: 1.0}, card) for card in cards]


def best_match(
    design: VoiceDesign,
    candidates: Sequence[Candidate],
    heard: Sequence[HeardVoice] = (),
    *,
    seed: int = 0,
) -> Candidate:
    """Return the candidate that fits best while standing apart from ``heard``."""
    luck = random.Random(seed)
    scored = [
        (
            misfit(design, option.card)
            + _ALREADY_HEARD * crowding(option, heard)
            + _LUCK * luck.random(),
            number,
        )
        for number, option in enumerate(candidates)
    ]
    return candidates[min(scored)[1]]


def misfit(design: VoiceDesign, card: VoiceCard) -> float:
    """How far a voice is from the design. Zero is perfect; about 10 is another person."""
    pitch_gap = abs(semitones(target_pitch_hz(design, card.gender), pitch_of(card)))
    # A child's pitch has to be reached by shifting, and every semitone of that is heard.
    pitch_weight = _PITCH_PER_SEMITONE * (2 if design.age.value < ADULT_AGE else 1)
    return (
        _gender_gap(design, card)
        + _AGE_PER_DECADE * min(abs(design.age.value - card.age) / 10, _MOST_DECADES)
        + _accent_gap(design.accent.value, card.accent)
        + pitch_weight * min(pitch_gap, 12.0)
        + _timbre_gap(design.timbre.value, card.timbre)
        + _POOR_QUALITY * (1 - card.quality) ** 2
    )


def crowding(option: Candidate, heard: Iterable[HeardVoice]) -> float:
    """0 when nobody sounds like this yet, 1 and more when somebody is using this voice.

    The nearest voice counts in full. The rest adds a little, so that a large cast spreads
    over all voices instead of settling on a few that are only just different enough.
    """
    nearness = sorted((_nearness(option, other) for other in heard), reverse=True)
    return nearness[0] + 0.15 * sum(nearness[1:]) if nearness else 0.0


def _nearness(option: Candidate, other: HeardVoice) -> float:
    shared = sum(min(share, other.parts.get(voice, 0.0)) for voice, share in option.parts.items())
    # Half of a voice in the mix is far less than half as recognisable as the whole.
    likeness = math.pow(shared, 1.5)
    if other.pitch_hz is None:
        return likeness
    return likeness * math.exp(-abs(semitones(pitch_of(option.card), other.pitch_hz)) / 6)


def _gender_gap(design: VoiceDesign, card: VoiceCard) -> float:
    wanted, offered = design.gender.value, card.gender
    if design.age.value <= _VOICE_BREAKS < card.age:
        return _WRONG_GENDER if offered is Gender.MALE else 0.0
    if wanted is offered or Gender.NEUTRAL in (wanted, offered):
        return 0.0
    return _WRONG_GENDER


def _accent_gap(wanted: str, offered: str) -> float:
    """Compare accents written like ``en-GB`` or ``en-GB (Scottish)``."""
    if not wanted or not offered:
        return 0.0
    (want_tag, want_note), (have_tag, have_note) = map(_read_accent, (wanted, offered))
    if want_tag[0] != have_tag[0]:
        return _WRONG_LANGUAGE
    if want_tag[1:2] and want_tag[1:2] != have_tag[1:2]:
        return _WRONG_REGION
    same = have_note == want_note or bool(have_note and have_note in want_note)
    return 0.0 if same else _WRONG_LOCALITY


def _read_accent(accent: str) -> tuple[list[str], str]:
    tag, _, note = accent.lower().partition("(")
    return tag.strip().split("-"), note.strip(" )")


def _timbre_gap(wanted: tuple[Timbre, ...], offered: tuple[Timbre, ...]) -> float:
    missing = sum(timbre not in offered for timbre in wanted) / max(1, len(wanted))
    clashes = sum(frozenset((a, b)) in _CLASHES for a in wanted for b in offered)
    unasked = bool(_MARKED & set(offered) - set(wanted))
    return _MISSING_TIMBRE * missing + _OPPOSITE_TIMBRE * clashes + _UNASKED_TIMBRE * unasked
