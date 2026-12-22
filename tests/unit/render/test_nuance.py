"""Lines differ from one another the way they do when people read."""

import numpy as np
import pytest
from manuscripts import build

from recitara.domain.settings import ProductionSettings, ReadingStyle
from recitara.render.nuance import Nuance, plan_nuances
from recitara.render.utterances import plan_utterances

SETTINGS = ProductionSettings()
LINE = "The rain had been falling on the roofs of the old town since early in the morning. "


def nuances(
    *paragraphs: str | list[str], settings: ProductionSettings = SETTINGS, max_chars: int = 400
) -> list[Nuance]:
    chapter, script = build(*paragraphs)
    takes = plan_utterances(chapter, script, settings, max_chars=max_chars)
    return plan_nuances(chapter, takes, settings)


def average(field: str, chosen: list[Nuance]) -> float:
    return float(np.mean([getattr(nuance, field) for nuance in chosen]))


def test_the_same_script_is_always_read_the_same_way_and_another_seed_differently() -> None:
    other = SETTINGS.model_copy(update={"seed": 8})
    assert nuances(LINE * 5) == nuances(LINE * 5)
    assert nuances(LINE * 5) != nuances(LINE * 5, settings=other)


def test_narration_varies_about_as_much_as_a_human_reader() -> None:
    chosen = nuances(*[LINE * 4] * 60)
    assert 0.7 < np.std([n.pitch for n in chosen]) < 1.4
    assert 0.5 < np.std([n.level_db for n in chosen]) < 1.2
    assert 0.04 < np.std([n.tempo for n in chosen]) < 0.09
    assert abs(average("pitch", chosen)) < 0.2, "the narrator stays the same person"
    assert average("tempo", chosen) == pytest.approx(1.0, abs=0.02)


def test_a_paragraph_starts_higher_and_louder_than_it_ends_and_only_then_falls() -> None:
    chosen = nuances(*[LINE * 4] * 60)
    first, middle, last = chosen[::4], chosen[1::4], chosen[3::4]
    assert average("pitch", first) > average("pitch", last) + 0.7
    assert average("level_db", first) > average("level_db", last) + 0.4
    assert average("end", middle) > average("end", last) + 0.8


def test_a_tag_is_thrown_away() -> None:
    lines = [["bob:“I shall go home at once,”", " said Bob, ", "bob:“and stay there.”"]] * 40
    tags = nuances(*lines)[1::3]
    assert average("tempo", tags) > 1.12
    assert average("level_db", tags) < -1.5
    assert average("pitch", tags) < -1.0
    assert average("end", tags) > 1.0, "the sentence is not over yet"


def test_what_follows_a_speech_but_is_not_a_tag_is_ordinary_narration() -> None:
    action = nuances(*[["bob:“I shall go home.”", " He took his hat and left."]] * 40)[1::2]
    assert average("tempo", action) < 1.05


def test_a_sentence_in_two_takes_stays_in_the_air() -> None:
    first, second = nuances(
        "The sky became suddenly overcast with clouds, a curious stillness held the air; "
        "and a great flight of rooks passed silently over the heads of the travellers.",
        max_chars=100,
    )
    assert first.end > 3
    assert second.start < -2
    assert second.end < 3


def test_plain_reading_varies_less_and_can_be_switched_off() -> None:
    plain = SETTINGS.model_copy(update={"reading_style": ReadingStyle.PLAIN})
    off = SETTINGS.model_copy(update={"variation": 0})
    text = [LINE * 4] * 40
    assert np.std([n.pitch for n in nuances(*text, settings=plain)]) < 0.8 * np.std(
        [n.pitch for n in nuances(*text)]
    )
    assert set(nuances(*text, settings=off)) == {Nuance()}
