"""What the best available voice still lacks, as instructions for the signal processing.

Kept modest on purpose. A voice moved by more than a few semitones sounds processed, and
a listener forgives a slightly wrong age sooner than a robot.
"""

import math

import numpy as np

from recitara.domain.evidence import Basis
from recitara.domain.voice import Gender, Timbre, VoiceCard, VoiceDesign, VoiceShaping

_ADULT_HZ = {Gender.FEMALE: 200.0, Gender.MALE: 116.0, Gender.NEUTRAL: 158.0}
_CHILD_HZ = 270.0
"""An eight-year-old reading aloud; boys and girls hardly differ."""
_PITCH_RANGE_ST = 4.0
"""What pitch = 1 means: the high end for people of the same age and gender."""

# The size of a voice: length of the vocal tract in cm by age, after Story, Vorperian et al.,
# "An age-dependent vocal tract model for males and females" (2018). Straight lines between.
_TRACT_AGES = (4, 8, 10, 12, 18)
_TRACT_CM = {
    Gender.MALE: (11.6, 13.0, 13.75, 14.5, 17.6),
    Gender.FEMALE: (11.4, 12.7, 13.25, 13.8, 15.6),
}
_MAX_SIZE_ST = 3.0

_IGNORE_ST = 0.75
_MAX_SHIFT_ST = 2.5
_MAX_CHILD_SHIFT_ST = 4.5
_ADULT_AGE = 18
_OLD_AGE = 65


def semitones(target_hz: float, from_hz: float) -> float:
    """Distance between two pitches in semitones; positive if the target is higher."""
    return 12 * math.log2(target_hz / from_hz)


def target_pitch_hz(design: VoiceDesign) -> float:
    """Typical median pitch of a reader of this age and gender, moved by ``pitch``."""
    age = design.age.value
    adult = _ADULT_HZ[design.gender.value]
    if age < _ADULT_AGE:
        # Falls slowly until puberty, then fast, and much further for boys.
        youth = 1.0 if age <= 8 else max(0.0, (_ADULT_AGE - age) / (_ADULT_AGE - 8)) ** 0.7
        base = adult * (_CHILD_HZ / adult) ** youth
    else:
        # Men's voices rise a little in old age, women's fall.
        decades = max(0.0, (min(age, 90) - 55) / 10)
        drift = {Gender.MALE: 0.5, Gender.FEMALE: -0.6, Gender.NEUTRAL: 0.0}[design.gender.value]
        base = adult * 2 ** (drift * decades / 12)
    return float(base * 2 ** (design.pitch.value * _PITCH_RANGE_ST / 12))


def shaping_for(
    design: VoiceDesign, card: VoiceCard, *, native_pitch: bool = False, native_pace: bool = True
) -> VoiceShaping:
    """Describe the remaining gap between ``card`` and ``design``.

    With ``native_pitch`` or ``native_pace`` the engine gets there by itself, so nothing is
    asked for here.
    """
    wanted = set(design.timbre.value) - set(card.timbre)
    pitch = 0.0 if native_pitch else _pitch_shift(design, card)
    return VoiceShaping(
        pitch_semitones=round(pitch, 2),
        formant_semitones=round(_formant_shift(design, card, wanted), 2),
        tempo=round(_tempo(design, card) * (1.0 if native_pace else design.pace.value), 3),
        roughness=round(_roughness(design, card, wanted), 2),
        breathiness=0.3 if Timbre.BREATHY in wanted else 0.12 if Timbre.SOFT in wanted else 0.0,
        tremor=round(_frailty(design, card) * 0.4, 2),
    )


def _pitch_shift(design: VoiceDesign, card: VoiceCard) -> float:
    if card.pitch_hz is None:
        return 0.0
    gap = semitones(target_pitch_hz(design), card.pitch_hz)
    if abs(gap) < _IGNORE_ST:
        return 0.0
    child = design.age.value < _ADULT_AGE <= card.age
    limit = _MAX_CHILD_SHIFT_ST if child else _MAX_SHIFT_ST
    return max(-_MAX_SHIFT_ST, min(limit, gap))


def _formant_shift(design: VoiceDesign, card: VoiceCard, wanted: set[Timbre]) -> float:
    """A child is smaller than the grown-up who plays it, and one hears that as formants."""
    shift = 0.0
    if design.age.value < _ADULT_AGE:
        wanted_cm = _tract_cm(design.gender.value, design.age.value)
        shift = 12 * math.log2(_tract_cm(card.gender, card.age) / wanted_cm)
        shift = max(0.0, min(_MAX_SIZE_ST, shift))
    shift -= 1.0 * bool(wanted & {Timbre.BOOMING, Timbre.DARK})
    shift += 1.0 * bool(wanted & {Timbre.THIN, Timbre.SHRILL, Timbre.BRIGHT})
    return max(-1.5, min(3.5, shift))


def _tract_cm(gender: Gender, age: int) -> float:
    if gender is Gender.NEUTRAL:
        return (_tract_cm(Gender.MALE, age) + _tract_cm(Gender.FEMALE, age)) / 2
    return float(np.interp(age, _TRACT_AGES, _TRACT_CM[gender]))


def _tempo(design: VoiceDesign, card: VoiceCard) -> float:
    """Slow old people down, but only if nobody has given the pace any thought."""
    if design.pace.basis is not Basis.DEFAULT:
        return 1.0
    return 1 - 0.08 * _frailty(design, card)


def _roughness(design: VoiceDesign, card: VoiceCard, wanted: set[Timbre]) -> float:
    asked = 0.35 if wanted & {Timbre.GRAVELLY, Timbre.CREAKY} else 0.0
    return min(0.5, asked + 0.15 * _frailty(design, card))


def _frailty(design: VoiceDesign, card: VoiceCard) -> float:
    """0 for anyone under 65, 1 at 90; less if the voice itself already sounds old."""
    age = design.age.value
    if age < _OLD_AGE:
        return 0.0
    missing = max(0.3, min(1.0, (age - card.age) / 30))
    return min(1.0, 0.3 + (age - _OLD_AGE) / 35) * missing
