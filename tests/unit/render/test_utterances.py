"""The verbatim promise holds one level further down: takes cover segments exactly."""

import random

import pytest
from manuscripts import build

from recitara.domain.book import Chapter
from recitara.domain.delivery import Delivery, Emotion, Loudness, Vocalisation
from recitara.domain.script import ChapterScript, CoverageError, verify_coverage
from recitara.domain.settings import CastMode, ProductionSettings, ReadingStyle
from recitara.render.utterances import Utterance, plan_utterances, verify_utterances

FULL = ProductionSettings()
SINGLE = ProductionSettings(cast_mode=CastMode.SINGLE_READER)


def said(chapter: Chapter, utterances: list[Utterance]) -> list[str]:
    return [chapter.slice(u.start, u.end).strip() for u in utterances]


def test_short_sentences_flow_together_and_long_ones_stand_alone() -> None:
    long = "The rain had been falling on the roofs of the old town since early that morning. "
    chapter, script = build(long + long + "It stopped. He rose.")
    takes = said(chapter, plan_utterances(chapter, script, FULL, max_chars=400))
    assert takes == [long.strip(), f"{long}It stopped. He rose."]


def test_a_tag_is_a_take_of_its_own_in_a_full_cast_and_part_of_the_flow_for_one_reader() -> None:
    chapter, script = build(["bob:“Who is there?”", " asked Bob. ", "bob:“Speak!”"])
    full = plan_utterances(chapter, script, FULL, max_chars=400)
    assert [u.speaker for u in full] == ["bob", "narrator", "bob"]
    (single,) = plan_utterances(chapter, script, SINGLE, max_chars=400)
    assert single.speaker == "narrator"
    assert single.segment_ids == ("c0-p0-s0", "c0-p0-s1", "c0-p0-s2")


def test_two_characters_are_never_in_one_take_nor_are_two_manners() -> None:
    whisper = {"c0-p1-s2": Delivery(loudness=Loudness.WHISPER)}
    chapter, script = build(
        ["ann:“Yes.”", " ", "bob:“No.”"], ["ann:“So.”", " ", "ann:“Ssh.”"], deliveries=whisper
    )
    script = script.model_copy(
        update={
            "segments": tuple(s for s in script.segments if chapter.slice(s.start, s.end) != " ")
        }
    )
    takes = plan_utterances(chapter, script, FULL, max_chars=400)
    assert [u.speaker for u in takes] == ["ann", "bob", "ann", "ann"]


def test_the_limit_counts_what_is_spoken_not_what_is_written() -> None:
    chapter, script = build("In 1575, or 1576, or 1577, he disappeared.")

    def spoken(text: str) -> int:
        return sum(25 if token[:1].isdigit() else len(token) + 1 for token in text.split())

    takes = plan_utterances(chapter, script, FULL, max_chars=50, spoken_length=spoken)
    assert len(takes) > 1
    assert all(spoken(t) <= 50 for t in said(chapter, takes))


def test_plain_reading_drops_the_acting_but_not_all_of_the_manner() -> None:
    acted = Delivery(
        emotion=Emotion.ANGRY,
        loudness=Loudness.SHOUT,
        pace=1.5,
        vocalisations=(Vocalisation.PANTING,),
    )
    chapter, script = build(["bob:“Out!”"], deliveries={"c0-p0-s0": acted})
    plain = ProductionSettings(reading_style=ReadingStyle.PLAIN)
    (take,) = plan_utterances(chapter, script, plain, max_chars=400)
    assert take.delivery.emotion is Emotion.NEUTRAL
    assert take.delivery.vocalisations == ()
    assert take.delivery.loudness is Loudness.LOUD
    assert 1.0 < take.delivery.pace < 1.2


@pytest.mark.parametrize("seed", range(60))
def test_any_script_is_covered_exactly_by_its_takes(seed: int) -> None:
    chance = random.Random(seed)
    chapter, script = random_script(chance)
    verify_coverage(chapter, script)
    limit = chance.choice([12, 40, 120, 400])
    for settings in (FULL, SINGLE):
        takes = plan_utterances(chapter, script, settings, max_chars=limit)
        covered: dict[str, str] = {}
        for take in takes:
            for part in take.parts:
                text = chapter.slice(part.start, part.end)
                covered[part.segment_id] = covered.get(part.segment_id, "") + text
        assert covered == {s.id: chapter.slice(s.start, s.end) for s in script.segments}
        by_id = {s.id: s for s in script.segments}
        for take in takes:
            segments = [by_id[i] for i in take.segment_ids]
            assert len({s.paragraph for s in segments}) == 1
            if settings is FULL:
                assert {s.speaker for s in segments} == {take.speaker}
            for edge in (take.start, take.end):
                around = chapter.text[max(0, edge - 1) : edge + 1]
                inside_a_word = len(around) == 2 and around.isalnum()
                assert not inside_a_word or edge in {b for s in segments for b in (s.start, s.end)}


def random_script(chance: random.Random) -> tuple[Chapter, ChapterScript]:
    pool = "the Mr. house, — ghost; he “Well,” 1575 blood-stain St. wept? No! so… (I) a"
    words = pool.split()

    def sentence() -> str:
        return " ".join(chance.choice(words) for _ in range(chance.randint(1, 30)))

    paragraphs: list[str | list[str]] = []
    for _ in range(chance.randint(1, 5)):
        parts = []
        for number in range(chance.randint(1, 5)):
            who = chance.choice(["", "", "ann:", "bob:"])
            parts.append(f"{who}“{sentence()}” " if who else f"{sentence()} ")
            if number == 0:
                parts[0] = parts[0].lstrip()
        parts[-1] = parts[-1].rstrip()
        paragraphs.append(parts)
    return build(*paragraphs)


def test_a_missing_or_doubled_take_is_caught() -> None:
    chapter, script = build("One is here. " * 12 + "Two.", "Three.")
    takes = plan_utterances(chapter, script, FULL, max_chars=80)
    for broken in (takes[1:], takes[:-1], [takes[0], *takes], takes[:1] + takes[2:]):
        with pytest.raises(CoverageError):
            verify_utterances(script, broken)
