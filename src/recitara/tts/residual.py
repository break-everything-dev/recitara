"""What the best available voice still lacks, as instructions for the signal processing.

Kept modest on purpose. A voice moved by more than a few semitones sounds processed, and
a listener forgives a slightly wrong age sooner than a robot.
"""

import math

import numpy as np

from recitara.domain.evidence import Basis
from recitara.domain.voice import Gender, Timbre, VoiceCard, VoiceDesign, VoiceShaping

_ADULT_HZ = {Gender.FEMALE: 200.0, Gender.MALE: 116.0, Gender.NEUTRAL: 158.0}
_YOUNG_AGES = (8, 11, 13, 15, 18)
_YOUNG_HZ = {
    Gender.MALE: (265.0, 240.0, 200.0, 135.0, 118.0),
    Gender.FEMALE: (265.0, 240.0, 225.0, 212.0, 202.0),
}
"""Boys and girls hardly differ until about 12; then boys' voices break within three years."""
_AGEING_ST = {Gender.FEMALE: -0.6, Gender.MALE: 0.5, Gender.NEUTRAL: 0.0}
"""Change of pitch in semitones for every ten years beyond 55."""
_PITCH_RANGE_ST = 4.0
"""What pitch = 1 means: the high end for people of the same age and gender."""

# The size of a voice: length of the vocal tract in cm by age, after Story, Vorperian et al.,
# "An age-dependent vocal tract model for males and females" (2018). Straight lines between.
_TRACT_AGES = (4, 8, 10, 12, 18)
_TRACT_CM = {
    Gender.MALE: (11.6, 13.0, 13.75, 14.5, 17.6),
    Gender.FEMALE: (11.4, 12.7, 13.25, 13.8, 15.6),
}

_TOLERANCE_ST = 2.0
"""People of one age and gender differ by more than this, so an unshifted voice that is this
close is right as it is, and sounds better. Only what exceeds it is corrected."""
_WORTHWHILE_ST = 0.5
_MAX_SHIFT_ST = 2.5
_MAX_CHILD_SHIFT_ST = 3.5
_MAX_FORMANT_ST = 1.5
"""A listener-model rated voices with formants moved by 2.3 semitones or more half a point
worse out of five, and saw no loss below that. The rest of the way, a child is a small adult."""
_MAX_ROUGHNESS = 0.2
"""At 0.4 the voice buzzes: 18 % shimmer, where human readers of any age have 8 to 10 %."""
ADULT_AGE = 18
_OLD_AGE = 65


def semitones(target_hz: float, from_hz: float) -> float:
    """Distance between two pitches in semitones; positive if the target is higher."""
    return 12 * math.log2(target_hz / from_hz)


def target_pitch_hz(design: VoiceDesign, reader: Gender) -> float:
    """The median pitch this character should have.

    If the gender is open, that of the ``reader`` counts: aiming halfway between men and
    women would favour high men and low women, whoever they are.
    """
    gender = design.gender.value if design.gender.value is not Gender.NEUTRAL else reader
    typical = typical_pitch_hz(gender, design.age.value)
    return float(typical * 2 ** (design.pitch.value * _PITCH_RANGE_ST / 12))


def pitch_of(card: VoiceCard) -> float:
    """The measured pitch of a voice or, failing that, what is usual for such a person."""
    return card.pitch_hz or typical_pitch_hz(card.gender, card.age)


def typical_pitch_hz(gender: Gender, age: int) -> float:
    """Median pitch of an ordinary reader of this gender and age."""
    adult = _ADULT_HZ[gender]
    if age < ADULT_AGE:
        if gender is Gender.NEUTRAL:
            both = (typical_pitch_hz(g, age) for g in (Gender.MALE, Gender.FEMALE))
            return sum(both) / 2
        return float(np.interp(age, _YOUNG_AGES, _YOUNG_HZ[gender]))
    # Men's voices rise a little in old age, women's fall.
    decades = max(0.0, (min(age, 90) - 55) / 10)
    return float(adult * 2 ** (_AGEING_ST[gender] * decades / 12))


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
        breathiness=0.18 if Timbre.BREATHY in wanted else 0.1 if Timbre.SOFT in wanted else 0.0,
        tremor=round(_frailty(design, card) * 0.2, 2),
    )


def _pitch_shift(design: VoiceDesign, card: VoiceCard) -> float:
    gap = semitones(target_pitch_hz(design, card.gender), pitch_of(card))
    if design.age.value < ADULT_AGE <= card.age:
        # A grown-up playing a child has to get all the way there.
        shift = max(-_MAX_SHIFT_ST, min(_MAX_CHILD_SHIFT_ST, gap))
    else:
        excess = max(0.0, abs(gap) - _TOLERANCE_ST)
        shift = math.copysign(min(_MAX_SHIFT_ST, excess), gap)
    return shift if abs(shift) >= _WORTHWHILE_ST else 0.0


def _formant_shift(design: VoiceDesign, card: VoiceCard, wanted: set[Timbre]) -> float:
    """A child is smaller than the grown-up who plays it, and one hears that as formants."""
    shift = 0.0
    if design.age.value < ADULT_AGE:
        wanted_cm = _tract_cm(design.gender.value, design.age.value)
        shift = 12 * math.log2(_tract_cm(card.gender, card.age) / wanted_cm)
        shift = max(0.0, shift)
    shift -= 1.0 * bool(wanted & {Timbre.BOOMING, Timbre.DARK})
    shift += 1.0 * bool(wanted & {Timbre.THIN, Timbre.SHRILL, Timbre.BRIGHT})
    return max(-1.0, min(_MAX_FORMANT_ST, shift))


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
    asked = 0.15 if wanted & {Timbre.GRAVELLY, Timbre.CREAKY} else 0.0
    return min(_MAX_ROUGHNESS, asked + 0.08 * _frailty(design, card))


def _frailty(design: VoiceDesign, card: VoiceCard) -> float:
    """0 for anyone under 65, 1 at 90; less if the voice itself already sounds old."""
    age = design.age.value
    if age < _OLD_AGE:
        return 0.0
    missing = max(0.3, min(1.0, (age - card.age) / 30))
    return min(1.0, 0.3 + (age - _OLD_AGE) / 35) * missing
