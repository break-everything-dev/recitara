from voice_designs import Designer

from recitara.domain.voice import Gender, Timbre, VoiceCard
from recitara.tts.matching import HeardVoice, best_match, crowding, singles


def card(
    name: str,
    gender: Gender = Gender.FEMALE,
    age: int = 35,
    pitch_hz: float = 200,
    accent: str = "en-GB",
    timbre: tuple[Timbre, ...] = (),
    quality: float = 0.7,
) -> VoiceCard:
    return VoiceCard(
        id=name,
        name=name,
        gender=gender,
        age=age,
        pitch_hz=pitch_hz,
        accent=accent,
        timbre=timbre,
        quality=quality,
    )


def test_gender_outweighs_every_other_quality(design: Designer) -> None:
    man = card("man", Gender.MALE, age=60, pitch_hz=110, timbre=(Timbre.WARM,), quality=1.0)
    woman = card("woman", age=25, pitch_hz=230, accent="en-US", quality=0.4)
    wanted = design(Gender.FEMALE, age=60, accent="en-GB", timbre=(Timbre.WARM,))
    assert best_match(wanted, singles([man, woman])).card.id == "woman"


def test_age_decides_between_two_women(design: Designer) -> None:
    options = singles([card("girl", age=18, pitch_hz=205), card("matron", age=60, pitch_hz=195)])
    assert best_match(design(age=62), options).card.id == "matron"
    assert best_match(design(age=16), options).card.id == "girl"


def test_a_small_boy_is_played_by_a_woman_and_a_youth_by_a_man(design: Designer) -> None:
    options = singles([card("woman", age=22, pitch_hz=215), card("man", Gender.MALE, 25, 125)])
    assert best_match(design(Gender.MALE, age=9), options).card.id == "woman"
    assert best_match(design(Gender.MALE, age=16), options).card.id == "man"


def test_an_unknown_narrator_may_be_an_ordinary_man_or_an_ordinary_woman(
    design: Designer,
) -> None:
    """Halfway between the two lies a high man, who used to win every time."""
    ordinary = card("man", Gender.MALE, pitch_hz=116, quality=0.8)
    high = card("high man", Gender.MALE, pitch_hz=150, quality=0.7)
    assert best_match(design(Gender.NEUTRAL), singles([high, ordinary])).card.id == "man"


def test_a_voice_in_use_gives_way_to_a_slightly_worse_one(design: Designer) -> None:
    options = singles([card("first", quality=0.9), card("second", quality=0.7, age=40)])
    assert best_match(design(), options).card.id == "first"
    assert best_match(design(), options, [HeardVoice({"first": 1.0}, 200)]).card.id == "second"


def test_a_voice_in_use_is_still_better_than_the_wrong_gender(design: Designer) -> None:
    options = singles([card("woman"), card("man", Gender.MALE, pitch_hz=115)])
    assert best_match(design(), options, [HeardVoice({"woman": 1.0}, 200)]).card.id == "woman"


def test_a_large_cast_uses_everybody_before_anybody_twice(design: Designer) -> None:
    options = singles([card(f"v{n}", age=30 + n, pitch_hz=190 + 4 * n) for n in range(6)])
    heard: list[HeardVoice] = []
    for _ in options:
        match = best_match(design(), options, heard)
        heard.append(HeardVoice(match.parts, match.card.pitch_hz))
    assert len({next(iter(voice.parts)) for voice in heard}) == len(options)


def test_blends_that_share_a_voice_crowd_each_other_in_proportion() -> None:
    [option] = singles([card("a")])
    half = crowding(option, [HeardVoice({"a": 0.5, "b": 0.5}, 200)])
    most = crowding(option, [HeardVoice({"a": 0.9, "b": 0.1}, 200)])
    assert 0 < half < most < 1


def test_an_old_lord_is_british_first_and_old_second(design: Designer) -> None:
    options = singles(
        [
            card("texan", Gender.MALE, age=75, pitch_hz=115, accent="en-US"),
            card("student", Gender.MALE, age=22, pitch_hz=115, accent="en-GB"),
        ]
    )
    assert best_match(design(Gender.MALE, age=75, accent="en-GB"), options).card.id == "student"
    assert best_match(design(Gender.MALE, age=75), options).card.id == "texan"


def test_a_plain_british_request_avoids_a_marked_regional_accent(design: Designer) -> None:
    options = singles([card("scot", accent="en-GB (Scottish)"), card("london")])
    assert best_match(design(accent="en-GB"), options).card.id == "london"
    assert best_match(design(accent="en-GB (Scottish)"), options).card.id == "scot"


def test_another_seed_may_choose_among_equals_and_the_same_seed_never_changes_its_mind(
    design: Designer,
) -> None:
    options = singles([card(f"v{n}") for n in range(8)])
    choices = [best_match(design(), options, seed=seed).card.id for seed in range(12)]
    assert len(set(choices)) > 2
    assert choices == [best_match(design(), options, seed=seed).card.id for seed in range(12)]
