"""What the cast page says about people and voices."""

import pytest
from window_builders import canterville_cast, chapter, character, long_cast

from recitara.desktop.model.cast_list import (
    CastFilter,
    filter_cast,
    group_by_role,
    is_mostly_inferred,
)
from recitara.desktop.model.phases import later_phase, voice_stretches, with_phase
from recitara.desktop.model.voice_colour import assign_colours
from recitara.desktop.model.voice_words import accent_word, describe_voice, gender_word
from recitara.domain.cast import CharacterRole, VoicePhase
from recitara.domain.evidence import Basis
from recitara.domain.voice import Gender, VoiceDesign

PEOPLE = canterville_cast().characters


def names(characters):
    return [c.name for c in characters]


def test_a_description_lists_what_is_known_and_where_it_comes_from():
    virginia = canterville_cast().get("virginia-otis")
    assert describe_voice(virginia.design)[:3] == [
        ("gender", "a girl’s voice", Basis.DOCUMENTED),
        ("age", "about 15", Basis.DOCUMENTED),
        ("pitch", "rather high", Basis.INFERRED),
    ]


def test_a_description_makes_nothing_up_about_somebody_the_book_is_silent_about():
    phrases = describe_voice(VoiceDesign())
    assert [p.text for p in phrases] == ["a voice of no particular gender"]


def test_children_are_called_girls_and_boys():
    assert gender_word(Gender.MALE, 9) == "a boy’s voice"
    assert gender_word(Gender.MALE, 40) == "a man’s voice"
    assert gender_word(Gender.NEUTRAL, 7) == "a child’s voice"


@pytest.mark.parametrize(
    ("tag", "words"),
    [
        ("en-GB", "British English"),
        ("en-GB (rural)", "British English, rural"),
        ("en-US", "American English"),
        ("fr", "French"),
        ("en-KE", "English (KE)"),
        ("somewhere in the north", "somewhere in the north"),
        ("", ""),
    ],
)
def test_accents_are_read_as_languages(tag, words):
    assert accent_word(tag) == words


def test_a_search_looks_at_other_names_and_ignores_capitals_and_accents():
    assert names(filter_cast(PEOPLE, "GHOST")) == ["Sir Simon de Canterville"]
    zoe = character(name="Zoë Müller")
    assert filter_cast([zoe], "zoe mul") == [zoe]


def test_a_search_combines_words_and_filter():
    assert names(filter_cast(PEOPLE, "", CastFilter.LOCKED)) == ["Lord Canterville"]
    assert filter_cast(PEOPLE, "otis", CastFilter.LOCKED) == []
    assert names(filter_cast(PEOPLE, "", CastFilter.PHASES)) == ["Sir Simon de Canterville"]


def test_the_filter_knows_who_the_book_says_little_about():
    inferred = [c.id for c in PEOPLE if is_mostly_inferred(c)]
    assert "narrator" in inferred
    assert "virginia-otis" not in inferred


def test_the_cast_is_ordered_like_a_programme():
    groups = group_by_role(long_cast().characters)
    roles = CharacterRole
    assert [role for role, _ in groups] == [
        roles.NARRATOR,
        roles.MAIN,
        roles.SUPPORTING,
        roles.MINOR,
    ]
    lines = [c.line_count for c in groups[1][1]]
    assert lines == sorted(lines, reverse=True)


def test_no_two_characters_look_alike_even_in_a_cast_of_forty_six():
    colours = assign_colours(long_cast().characters)
    assert len(colours) == len(set(colours.values())) == 46
    assert "narrator" not in colours


BOOK = [chapter(0), chapter(1), chapter(2, words=2000)]


def phase(index, **changes):
    values = {"label": f"from {index}", "chapter": index, "paragraph": 0, "design": VoiceDesign()}
    return VoicePhase(**{**values, **changes})


def stretches(*phases):
    return [
        (s.phase, s.start, s.end) for s in voice_stretches(character(phases=tuple(phases)), BOOK)
    ]


def test_a_life_starts_with_the_ordinary_voice_unless_a_phase_begins_on_the_first_page():
    assert stretches(phase(2)) == [(None, 0, 0.5), (0, 0.5, 1)]
    assert stretches(phase(0), phase(1)) == [(0, 0, 0.25), (1, 0.25, 1)]


def test_phases_stay_in_the_order_of_the_book_when_one_is_moved():
    moved = with_phase([phase(0), phase(1)], phase(2, label="moved"), 0)
    assert [p.label for p in moved] == ["from 1", "moved"]


def test_a_new_phase_joins_the_others():
    assert [p.chapter for p in with_phase([phase(2)], phase(1))] == [1, 2]


def test_a_first_change_is_offered_for_the_second_half_then_for_the_chapter_after():
    first = later_phase(character(), BOOK)
    assert (first.chapter, first.paragraph) == (2, 0)
    assert later_phase(character(phases=(phase(1),)), BOOK).chapter == 2
    last = later_phase(character(phases=(phase(2),)), BOOK)
    assert (last.chapter, last.paragraph) == (2, 1)
