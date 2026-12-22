import pytest
from voice_designs import Designer

from recitara.domain.voice import Gender, Timbre, VoiceCard
from recitara.tts.residual import shaping_for, target_pitch_hz

WOMAN = VoiceCard(id="w", name="w", gender=Gender.FEMALE, age=22, pitch_hz=215)
MAN = VoiceCard(id="m", name="m", gender=Gender.MALE, age=45, pitch_hz=112)


def test_a_boy_sounds_like_a_child_and_not_like_a_small_man(design: Designer) -> None:
    ages = (6, 10, 13, 16, 30)
    pitches = [target_pitch_hz(design(Gender.MALE, age=age), Gender.MALE) for age in ages]
    assert pitches == sorted(pitches, reverse=True)
    assert pitches[1] > 220
    assert pitches[-1] == pytest.approx(116)


def test_men_rise_and_women_fall_in_old_age(design: Designer) -> None:
    man, woman = (
        target_pitch_hz(design(gender, age=85), gender)
        / target_pitch_hz(design(gender, age=40), gender)
        for gender in (Gender.MALE, Gender.FEMALE)
    )
    assert woman < 1 < man


def test_a_child_gets_a_smaller_head_as_well_as_a_higher_voice(design: Designer) -> None:
    shaping = shaping_for(design(Gender.MALE, age=9), WOMAN)
    assert shaping.formant_semitones > 1
    assert 0 < shaping.pitch_semitones <= 3.5


@pytest.mark.parametrize("age", [5, 10, 60, 95])
def test_shaping_stays_where_nobody_hears_the_machine(design: Designer, age: int) -> None:
    everything = design(Gender.MALE, age=age, timbre=tuple(Timbre))
    for card in (WOMAN, MAN):
        shaping = shaping_for(everything, card)
        assert abs(shaping.formant_semitones) <= 1.5
        assert max(shaping.roughness, shaping.tremor, shaping.breathiness) <= 0.2


def test_adults_are_never_shifted_into_a_cartoon(design: Designer) -> None:
    giant = shaping_for(design(Gender.MALE, pitch=-1, timbre=(Timbre.BOOMING,)), WOMAN)
    assert giant.pitch_semitones == -2.5
    assert giant.formant_semitones >= -1.5


def test_a_near_enough_voice_is_left_untouched(design: Designer) -> None:
    shaping = shaping_for(design(Gender.MALE, age=45), MAN)
    assert (shaping.pitch_semitones, shaping.formant_semitones, shaping.tremor) == (0, 0, 0)


def test_frailty_grows_with_age_and_shrinks_if_the_voice_is_already_old(design: Designer) -> None:
    old, ancient = (shaping_for(design(Gender.MALE, age=age), MAN) for age in (68, 88))
    assert 0 < old.tremor < ancient.tremor <= 0.2
    veteran = MAN.model_copy(update={"age": 80})
    assert shaping_for(design(Gender.MALE, age=88), veteran).tremor < ancient.tremor


def test_old_people_are_slowed_down_only_if_nobody_set_the_pace(design: Designer) -> None:
    assert shaping_for(design(age=85), WOMAN).tempo < 1
    assert shaping_for(design(age=85, pace=1.2), WOMAN).tempo == 1


def test_pace_becomes_tempo_for_engines_that_have_only_one_speed(design: Designer) -> None:
    assert shaping_for(design(pace=1.2), WOMAN, native_pace=False).tempo == pytest.approx(1.2)


def test_only_what_the_voice_lacks_is_added(design: Designer) -> None:
    wanted = design(Gender.MALE, age=45, timbre=(Timbre.GRAVELLY,))
    rough = MAN.model_copy(update={"timbre": (Timbre.GRAVELLY,)})
    assert shaping_for(wanted, MAN).roughness > 0.1
    assert shaping_for(wanted, rough).roughness == 0
