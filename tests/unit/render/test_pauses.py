"""Silences follow the punctuation, the turn-taking and the mood."""

import pytest
from manuscripts import build

from recitara.domain.delivery import Delivery, Emotion
from recitara.domain.script import Scene
from recitara.domain.settings import PauseSettings, ProductionSettings
from recitara.render.pauses import pause_inside, plan_pauses
from recitara.render.utterances import plan_utterances

SETTINGS = ProductionSettings(variation=0)
HUMAN = ProductionSettings()


def pauses(
    *paragraphs: str | list[str], settings: ProductionSettings = SETTINGS, **options: object
) -> list[float]:
    chapter, script = build(*paragraphs, **options)  # type: ignore[arg-type]
    takes = plan_utterances(chapter, script, settings, max_chars=100)
    return plan_pauses(chapter, script, takes, settings)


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
    assert 0.12 <= tag <= 0.25
    assert tag < sentence < paragraph < new_scene < scene_break
    assert scene_break == SETTINGS.pauses.scene_break


def test_a_question_with_a_tag_is_one_thought_but_an_action_after_speech_is_not() -> None:
    tag = first(["bob:“Who is there?”", " asked the old man in a low voice."])
    action = first(["bob:“Who is there?”", " The old man looked round in a hurry."])
    assert 2 * tag < action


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
    assert after_heading == SETTINGS.pauses.after_heading
    assert end == SETTINGS.pauses.chapter_end


def test_people_pause_unevenly_but_the_same_script_always_sounds_the_same() -> None:
    paragraphs = [LONG] * 200
    once, again = (pauses(*paragraphs, settings=HUMAN)[:-1] for _ in range(2))
    assert once == again
    usual = HUMAN.pauses.paragraph
    low, middle, high = (sorted(once)[int(q * len(once))] for q in (0.1, 0.5, 0.9))
    assert middle == pytest.approx(usual, rel=0.08)
    assert low < 0.8 * usual
    assert high > 1.25 * usual
    assert 0.6 * usual < min(once) < max(once) < 1.75 * usual


def test_a_short_pause_before_a_tag_varies_less_than_one_between_paragraphs() -> None:
    def spread(*paragraph: str | list[str]) -> float:
        found = pauses(*list(paragraph) * 100, settings=HUMAN)[::2]
        return max(found) / min(found)

    tag = spread(["bob:“I shall go home at once,”", " said Bob."])
    assert tag < 0.7 * spread(LONG, LONG)


def test_a_sentence_cut_in_two_barely_pauses() -> None:
    base = PauseSettings()
    assert pause_inside("over the hills and ", base) < pause_inside("over the hills, ", base)
    assert pause_inside("over the hills, ", base) < pause_inside("over the hills. ", base)
    assert pause_inside("over the hills . . . ", base) > pause_inside("over the hills. ", base)
