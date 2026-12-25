"""What the cast page says about people and voices."""

import pytest
from window_builders import canterville_cast, chapter, character, long_cast

from recitara.contract.casts import MergeAction, MergeEntry, MergeReport
from recitara.contract.editing.characters import (
    change_phase,
    in_cast,
    remove_phase,
    rename,
    set_attribute,
)
from recitara.contract.editing.phases import (
    Outcome,
    first_heard,
    later_phase,
    outcome,
    voice_stretches,
    with_phase,
)
from recitara.contract.editing.voices import accents, changed_design, summary_of, toggled
from recitara.contract.wording.cast import merge_headline, merge_line, part_line, place_of
from recitara.contract.wording.voices import accent_word, describe_voice, gender_word
from recitara.desktop.model.cast_list import (
    CastFilter,
    filter_cast,
    group_by_role,
    is_mostly_inferred,
)
from recitara.desktop.model.stretches import as_drawn
from recitara.desktop.model.voice_colour import assign_colours
from recitara.domain.book import SourceRef, Span
from recitara.domain.cast import CharacterRole, VoicePhase
from recitara.domain.evidence import Basis, Evidence
from recitara.domain.voice import EngineVoice, Gender, Timbre, VoiceDesign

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


def test_a_voice_that_changes_on_the_first_pages_still_has_a_stretch_to_click_on():
    early = character(phases=(phase(0, paragraph=7), phase(1)))
    stretches = voice_stretches(early, BOOK)
    assert stretches[first_heard(stretches, BOOK)].phase == 0
    assert first_heard(stretches, BOOK[:1]) == 0
    drawn = as_drawn(stretches)
    assert all(width > 0.05 for _, width in drawn)
    assert drawn[0][0] == 0
    assert sum(width for _, width in drawn) == pytest.approx(1)


def test_what_a_person_decides_is_theirs():
    design = changed_design(VoiceDesign(), "pitch", 0.1 + 0.2)
    assert (design.pitch.value, design.pitch.basis) == (0.3, Basis.USER)
    assert changed_design(design, "age", 40.0).age.value == 40
    assert changed_design(design, "timbre", ["warm", "dark"]).timbre.value == (
        Timbre.WARM,
        Timbre.DARK,
    )
    assert changed_design(design, "gender", "female").gender.value is Gender.FEMALE


def test_an_attribute_nobody_has_stated_is_not_put_into_words():
    assert summary_of(VoiceDesign(), "pitch") == ""
    assert summary_of(changed_design(VoiceDesign(), "pitch", 0), "pitch") == "Medium pitch"


def test_a_fourth_word_for_a_timbre_is_not_added():
    three = (Timbre.WARM, Timbre.DARK, Timbre.SOFT)
    assert toggled(three, Timbre.THIN) == three
    assert toggled(three, Timbre.DARK) == (Timbre.WARM, Timbre.SOFT)


def test_an_unusual_accent_can_be_kept():
    offered = accents("en-GB (aristocratic)")
    assert offered[:2] == [
        ("", "No particular accent"),
        ("en-GB (aristocratic)", "British English, aristocratic"),
    ]
    assert len(accents("en-GB")) == len(offered) - 1


def test_a_change_is_made_to_whatever_the_character_has_become_meanwhile():
    louder = set_attribute(0, "energy", 0.9)
    old = character(phases=(phase(0), phase(1)))
    assert louder(old).phases[0].design.energy.value == 0.9
    assert louder(old).design == old.design
    # Somebody else has removed what we wanted to change.
    assert louder(character()) == character()
    assert change_phase(3, label="Late")(old) == old
    assert remove_phase(0)(old).phases == (old.phases[1],)


def test_changing_somebody_who_has_left_the_cast_changes_nothing():
    cast = canterville_cast()
    assert in_cast(cast, "nobody", rename("X", "", CharacterRole.MINOR)) == cast


def test_names_are_tidied_and_never_empty():
    changed = rename(" ", "Hiram\n\n Hiram \nthe Minister", CharacterRole.MAIN)(character())
    assert changed.name == "Mr. Otis"
    assert changed.aliases == ("Hiram", "the Minister")


def test_a_part_is_told_in_a_line():
    assert part_line(character(line_count=1)) == "Leading part, 1 line"
    narrator = character(role=CharacterRole.NARRATOR, aliases=("the Teller", "I"))
    assert part_line(narrator) == "Tells the story. Also the Teller and I"


def test_a_quotation_is_found_by_line_or_by_page():
    def quoted(**source):
        where = SourceRef(file="book.txt", **source)
        return Evidence(quote="…", span=Span(chapter=1, start=0, end=1), source=where)

    named = [chapter(0), chapter(1, title="II")]
    assert place_of(quoted(line=1312), named) == "Chapter II, line 1,312"
    assert place_of(quoted(line=3, page=40), []) == "Chapter 2, page 40"


def test_a_report_says_who_was_recognised_and_why_not():
    def met(action, **changes):
        return MergeEntry(character_id="a", name="Anne", action=action, **changes)

    assert merge_line(met(MergeAction.REUSED, matched_with="Miss Shirley")) == (
        "The voice from the other book (there: Miss Shirley)."
    )
    assert merge_line(met(MergeAction.NEW_VOICE, note="About 12 there.")) == (
        "Known from the other book, but with a new voice. About 12 there."
    )
    both = MergeReport(entries=(met(MergeAction.REUSED), met(MergeAction.ADDED)))
    assert merge_headline(both) == "1 voice from the other book will be heard again."
    assert "Nobody" in merge_headline(MergeReport())


def test_a_changed_description_says_what_became_of_the_voice():
    anna = EngineVoice(engine="kokoro", params={"speed": 1.0}, label="Anna")
    faster = anna.model_copy(update={"params": {"speed": 1.2}})
    assert outcome(anna, anna) is Outcome.SAME
    assert outcome(anna, faster) is Outcome.ADJUSTED
    assert outcome(anna, anna.model_copy(update={"label": "Bella"})) is Outcome.NEW
    assert outcome(None, anna) is Outcome.NONE
