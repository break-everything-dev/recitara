"""How a chapter looks on the page, and how it is followed while it is heard."""

import re

import pytest
from window_builders import canterville_chapters, canterville_scripts, segment

from recitara.contract.projects import TimelineEntry
from recitara.contract.requests import BackgroundRequest, CuePatch, ScenePatch, SegmentPatch
from recitara.desktop.model.attribution import lines_to_check, neighbour_to_check
from recitara.desktop.model.following import heard_at, passages, sentences
from recitara.desktop.model.live_line import LiveLine, live_line
from recitara.desktop.model.margin import MarginNote, stack_notes
from recitara.desktop.model.prose import TextRange, pieces_of
from recitara.desktop.model.script_changes import add_cue, change_cue, change_line, change_scene
from recitara.desktop.model.sounds import describe_atmosphere, whole_words
from recitara.desktop.model.typeset import dress, typeset
from recitara.domain.book import Chapter, Emphasis
from recitara.domain.evidence import Basis
from recitara.domain.script import Ambience, ChapterScript, Room, Scene, SoundCue

LINES = [
    segment(id="a", speaker_confidence=0.4),
    segment(id="b"),
    segment(id="c", speaker_confidence=0.5),
    segment(id="d", speaker_confidence=0.3, speaker_basis=Basis.USER),
]


def test_lines_to_check_are_the_unsure_ones_unless_the_user_has_decided():
    assert [line.id for line in lines_to_check(LINES)] == ["a", "c"]


@pytest.mark.parametrize(
    ("current", "direction", "found"),
    [
        (None, 1, "a"),
        (None, -1, "c"),
        ("a", 1, "c"),
        ("c", 1, "a"),
        ("a", -1, "c"),
        ("b", 1, "c"),  # Even from a line that is settled.
        ("b", -1, "a"),
    ],
)
def test_lines_to_check_can_be_stepped_through_round_and_round(current, direction, found):
    assert neighbour_to_check(LINES, current, direction).id == found


def test_stepping_ends_when_the_last_line_has_been_settled():
    assert neighbour_to_check([segment(id="x")], "x", 1) is None


@pytest.mark.parametrize(
    ("plain", "dressed"),
    [
        ('"My Lord," answered he, "I will."', "“My Lord,” answered he, “I will.”"),
        ("King's College", "King’s College"),
        ("\"'When a golden girl", "“‘When a golden girl"),
        ("Mr. Ghost--I mean Sir Simon", "Mr. Ghost—I mean Sir Simon"),
        ('Art,--"having had', "Art,—“having had"),
        ("tell 'em 'tis 'emptied'", "tell ’em ’tis ‘emptied’"),
    ],
)
def test_plain_punctuation_is_dressed(plain, dressed):
    assert typeset(plain) == dressed


def test_the_letter_before_a_slice_tells_that_a_mark_closes():
    assert typeset('" she said', ".") == "” she said"


def test_dressing_changes_no_word_of_the_book():
    for chapter in canterville_chapters():
        words = [re.findall(r"\w+", text) for text in (chapter.text, typeset(chapter.text))]
        assert words[0] == words[1]


SAID = "He said--quite calmly--that the old door's hinge creaked."


@pytest.mark.parametrize(
    ("part", "grown"),
    [("ld door's hin", "old door's hinge"), (" creaked.", "creaked"), ("--", None)],
)
def test_selected_words_grow_to_whole_words(part, grown):
    start = SAID.index(part)
    found = whole_words(SAID, TextRange(start, start + len(part)))
    assert (found and SAID[slice(*found)]) == grown


def test_selected_words_are_found_behind_dashes_that_are_shown_shorter():
    page = dress(SAID)
    shown = page.text.index("that")
    plain = page.plain(shown)
    assert SAID[plain:].startswith("that the old")
    assert page.shown(plain) == shown


def test_the_end_of_the_page_is_the_end_of_the_file():
    for text in ("", "Plain.", "--", 'He said "no"--', "A 🦉 hoots--twice."):
        page = dress(text)
        assert page.plain(len(page.text) + 9) == len(text)
        # Qt counts letters outside of the basic plane twice.
        assert page.shown(len(text)) == len(page.text.encode("utf-16-le")) // 2


LEAVES = Chapter(
    index=0,
    title="",
    text="The leaves rustled softly.",
    paragraphs=(),
    emphasis=(Emphasis(start=19, end=25),),
)
RUSTLE = SoundCue(id="leaves", at=4, until=18, sound="leaves")


def test_a_line_is_cut_where_italics_or_a_sound_begin_and_end():
    pieces = pieces_of(LEAVES, 0, 26, [RUSTLE])
    assert [(p.text, p.cue, p.emphasis) for p in pieces] == [
        ("The ", None, False),
        ("leaves rustled", "leaves", False),
        (" ", None, False),
        ("softly", None, True),
        (".", None, False),
    ]


def test_a_line_is_covered_exactly_when_a_sound_reaches_beyond_it():
    pieces = pieces_of(LEAVES, 0, 10, [RUSTLE])
    assert "".join(p.text for p in pieces) == "The leaves"
    assert pieces[-1].cue == "leaves"


def test_the_pieces_put_every_line_of_the_book_back_together():
    for script in canterville_scripts():
        page = canterville_chapters()[script.chapter]
        for line in script.segments:
            joined = "".join(p.text for p in pieces_of(page, line.start, line.end, script.cues))
            assert len(joined) == len(page.slice(line.start, line.end).replace("--", "—"))


def test_notes_stay_at_their_line_and_move_down_only_as_far_as_they_must():
    notes = [MarginNote("third", 200, 20), MarginNote("first", 0, 50), MarginNote("second", 30, 20)]
    assert stack_notes(notes, 10) == {"first": 0, "second": 60, "third": 200}


CALM = "Mr. Otis was calm and felt his own pulse, which was even. He opened the door slowly."
TIMELINE = [
    TimelineEntry(segment_id="a", start_s=0, end_s=10),
    TimelineEntry(segment_id="b", start_s=11, end_s=12),
]


def heard(time):
    page = " " * 100 + CALM
    line = segment(id="a", start=100, end=100 + len(CALM))
    found = heard_at(passages(TIMELINE, [line], page), page, time)
    return found and page[slice(*found)].strip()


def test_the_full_stop_of_a_title_ends_no_sentence():
    assert len(sentences(CALM)) == 2


def test_the_light_moves_from_sentence_to_sentence_inside_a_long_line():
    assert heard(1).startswith("Mr. Otis")
    assert heard(1).endswith("even.")
    assert heard(9) == "He opened the door slowly."


def test_the_light_stays_on_the_last_sentence_during_a_line_it_does_not_know():
    assert heard(10.5) == heard(11.5) == "He opened the door slowly."
    assert heard(-1) is None


def test_a_few_words_grow_back_into_the_sentence_and_its_speaker():
    page, script = canterville_chapters()[0], canterville_scripts()[0]
    live = live_line('"We have not cared …', page, script)
    assert live.segment.speaker == "lord-canterville"
    assert live.text == '"We have not cared to live in the place ourselves,"'
    long = live_line("Her eldest son, christened Washington by his parents in …", page, script)
    assert long.text.startswith("Her eldest son")
    assert len(long.text) <= 245


def test_what_the_service_said_is_shown_when_the_text_is_not_there_yet():
    assert live_line("Some words …", None, None) == LiveLine("Some words …")
    assert live_line("", None, None) is None


SCENE = Scene(
    id="s1",
    first_paragraph=0,
    last_paragraph=2,
    mood="sombre, comic",
    room=Room.LARGE_ROOM,
    ambience=(Ambience(sound="rain", reason="It rains."),),
)
SCRIPT = ChapterScript(chapter=0, segments=tuple(LINES), scenes=(SCENE,), cues=(RUSTLE,))


def test_an_atmosphere_is_told_in_sentences():
    assert describe_atmosphere(SCENE) == "Sombre, comic. Sounds like a large room."


def test_a_changed_line_is_the_users_at_once():
    changed = change_line(LINES[0], SegmentPatch(speaker="nell")).expect(SCRIPT).segments[0]
    assert (changed.speaker, changed.speaker_basis) == ("nell", Basis.USER)
    assert not lines_to_check([changed])


def test_a_changed_sound_needs_no_evidence_and_an_unset_level_is_the_usual_one():
    louder = change_cue(RUSTLE, CuePatch(level=0.5)).expect(SCRIPT)
    assert louder.cues[0].level == 0.5
    usual = change_cue(louder.cues[0], CuePatch(level=None)).expect(louder)
    assert (usual.cues[0].level, usual.cues[0].sound) == (None, "leaves")
    assert usual.sounds_edited


def test_a_new_sound_goes_where_its_words_are_once_the_service_has_named_it():
    change = add_cue()
    assert change.expect(SCRIPT) == SCRIPT
    early = SoundCue(id="new", at=1, until=2, sound="bell")
    assert [c.id for c in change.settle(SCRIPT, early).cues] == ["new", "leaves"]


def test_backgrounds_that_stay_keep_their_reason():
    beds = [BackgroundRequest(sound="rain"), BackgroundRequest(sound="fire", level=0.1)]
    scene = change_scene(SCENE, ScenePatch(ambience=beds)).expect(SCRIPT).scenes[0]
    assert scene.ambience[0].reason == "It rains."
    assert scene.ambience[1].basis is Basis.USER
    assert scene.mood == "sombre, comic"
