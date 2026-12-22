from voice_designs import Designer

from recitara.domain.delivery import Delivery, Emotion, Loudness, Vocalisation
from recitara.domain.voice import Gender, Timbre
from recitara.tts.direction import describe_delivery, describe_voice


def test_describes_a_character_like_a_casting_director(design: Designer) -> None:
    wanted = design(
        Gender.MALE,
        age=63,
        pitch=-0.6,
        pace=0.85,
        accent="en-GB (Yorkshire)",
        timbre=(Timbre.GRAVELLY,),
        description="Speaks like an oracle.",
    )
    assert describe_voice(wanted) == (
        "A man of 63 with a low and gravelly voice, Yorkshire accent, speaks slowly. "
        "Speaks like an oracle."
    )


def test_a_ten_year_old_is_a_boy_and_an_empty_design_is_still_a_sentence(design: Designer) -> None:
    assert describe_voice(design(Gender.MALE, age=10)).startswith("A boy of 10")
    assert describe_voice(design(accent="xx")) == "A woman of 35 with a natural voice."


def test_direction_covers_mood_effort_state_and_speed() -> None:
    line = Delivery(
        emotion=Emotion.AFRAID,
        intensity=0.9,
        loudness=Loudness.WHISPER,
        pace=1.2,
        vocalisations=(Vocalisation.PANTING,),
        note="As if someone might hear.",
    )
    assert describe_delivery(line) == (
        "Very frightened, in a whisper, out of breath, quickly. As if someone might hear."
    )


def test_a_neutral_line_needs_no_direction() -> None:
    assert describe_delivery(Delivery()) == ""
