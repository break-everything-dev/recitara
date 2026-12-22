"""Silences follow the punctuation, the turn-taking and the mood."""

import pytest
from manuscripts import build

from recitara.domain.delivery import Delivery, Emotion
from recitara.domain.script import Scene
from recitara.domain.settings import PauseSettings, ProductionSettings
from recitara.render.pauses import pause_inside, plan_pauses
from recitara.render.utterances import plan_utterances

SETTINGS = ProductionSettings()


def pauses(*paragraphs: str | list[str], **options: object) -> list[float]:
    chapter, script = build(*paragraphs, **options)  # type: ignore[arg-type]
    takes = plan_utterances(chapter, script, SETTINGS, max_chars=100)
    return plan_pauses(chapter, script, takes, SETTINGS)


def first(*paragraphs: str | list[str], **options: object) -> float:
    return pauses(*paragraphs, **options)[0]


LONG = "The rain had been falling on the roofs of the old town since early in the morning."


def test_silences_grow_from_tag_to_sentence_to_paragraph_to_scene() -> None:
    tag = first(["bob:“I shall go home at once,”", " said Bob."])
    sentence = first(f"{LONG} {LONG}")
    paragraph = first(LONG, LONG)
    new_scene = first(
        LONG,
        LONG,
        scenes=(
            Scene(id="a", first_paragraph=0, last_paragraph=0),
            Scene(id="b", first_paragraph=1, last_paragraph=1),
        ),
    )
    scene_break = first(LONG, "* * *", LONG)
    assert 0.12 <= tag <= 0.2
    assert tag < sentence < paragraph < new_scene < scene_break
    assert scene_break == pytest.approx(2.0, rel=0.11)


def test_a_question_with_a_tag_is_one_thought_but_an_action_after_speech_is_not() -> None:
    tag = first(["bob:“Who is there?”", " asked the old man in a low voice."])
    action = first(["bob:“Who is there?”", " The old man looked round in a hurry."])
    assert tag < 0.25 < action


def test_quick_exchanges_are_tighter_than_speeches() -> None:
    quick = first(["bob:“You?”"], ["ann:“Me.”"])
    slow = first([f"bob:“{LONG}”"], [f"ann:“{LONG}”"])
    assert quick < 0.8 * slow


@pytest.mark.parametrize(
    ("emotion", "shorter"), [(Emotion.ANGRY, True), (Emotion.SOLEMN, False), (Emotion.SAD, False)]
)
def test_mood_sets_the_tempo(emotion: Emotion, shorter: bool) -> None:
    mood = Delivery(emotion=emotion, intensity=1.0)
    neutral = first(["bob:“No, never.”"], ["ann:“Yes, now.”"])
    moved = first(
        ["bob:“No, never.”"],
        ["ann:“Yes, now.”"],
        deliveries={"c0-p0-s0": mood, "c0-p1-s0": mood},
    )
    assert (moved < neutral) is shorter


def test_a_heading_gets_room_and_the_chapter_ends_quietly() -> None:
    after_heading, end = pauses("It was dark.", heading="Chapter One")
    assert after_heading == pytest.approx(1.4, rel=0.11)
    assert end == SETTINGS.pauses.chapter_end


def test_variation_is_human_in_size_and_the_same_every_time() -> None:
    paragraphs = [LONG] * 40
    once, again = pauses(*paragraphs), pauses(*paragraphs)
    assert once == again
    between = once[:-1]
    assert len(set(between)) == len(between)
    assert all(0.63 <= p <= 0.77 for p in between)


def test_a_sentence_cut_in_two_barely_pauses() -> None:
    base = PauseSettings()
    assert pause_inside("over the hills and ", base) < pause_inside("over the hills, ", base)
    assert pause_inside("over the hills, ", base) < pause_inside("over the hills. ", base)
    assert pause_inside("over the hills . . . ", base) > pause_inside("over the hills. ", base)
