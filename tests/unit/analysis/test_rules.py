"""Reading without a model: who speaks, how, and what is heard."""

import pytest
from analysis_books import book_of

from recitara.analysis import Analysis, analyse_book
from recitara.analysis.tags import tag_after, tag_before
from recitara.domain.delivery import Emotion, Loudness, Vocalisation
from recitara.domain.evidence import Basis
from recitara.domain.script import Segment, SegmentKind
from recitara.domain.voice import Gender


def read(*chapters: str) -> Analysis:
    return analyse_book(book_of(*chapters), None)


def spoken(analysis: Analysis) -> list[Segment]:
    return [
        segment
        for script in analysis.scripts
        for segment in script.segments
        if segment.kind in (SegmentKind.DIALOGUE, SegmentKind.THOUGHT)
    ]


def speakers(*chapters: str) -> list[str]:
    return [segment.speaker for segment in spoken(read(*chapters))]


# --- Tags --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "subject"),
    [
        (" said she.", "she"),
        (" replied the old housekeeper in a low voice,", "the old housekeeper"),
        (" said Mr. Hiram B. Otis, rather angrily.", "Mr. Hiram B. Otis"),
        (" suddenly exclaimed one of the twins, who had been", "one of the twins"),
        (" gasped out the boy,", "the boy"),
        (" said Scrooge's nephew. ", "Scrooge's nephew"),
        (" cried Mr. Otis’s eldest son, who", "Mr. Otis’s eldest son"),
        (" said Scrooge's voice.", "Scrooge's"),
        (" the Duke of Cheshire answered.", "the Duke of Cheshire"),
        (" he turned to the window and said", "he"),
    ],
)
def test_the_subject_of_a_tag_behind_the_line(text: str, subject: str) -> None:
    tag = tag_after(text)
    assert tag is not None
    assert tag.subject == subject


@pytest.mark.parametrize(
    ("text", "subject"),
    [
        ("Suddenly Mrs. Otis saw a stain, and, quite unconscious of it, said to Mrs. Umney, ",
         "Mrs. Otis"),
        ("The old woman smiled, and answered in a low voice, ", "The old woman"),
        ("When Mr. Otis had ended, Lord Canterville shook his hand, and said: ",
         "Lord Canterville"),
        ("Then said the king: ", "the king"),
    ],
)  # fmt: skip
def test_the_subject_of_a_tag_before_the_line(text: str, subject: str) -> None:
    tag = tag_before(text)
    assert tag is not None
    assert tag.subject == subject


def test_narration_after_a_quotation_is_not_a_tag() -> None:
    assert tag_after(" as they were always getting swished. She said nothing.") is None


# --- Speakers ----------------------------------------------------------------------------


def test_two_people_take_turns() -> None:
    assert speakers(
        "“Where is it?” asked Anna.\n\n“Gone,” said Peter.\n\n“Gone?”\n\n“For ever.”"
    ) == ["anna", "peter", "anna", "peter"]


def test_whoever_is_addressed_does_not_answer_themselves() -> None:
    text = (
        "“Well,” said Anna.\n\n“Well,” said Peter.\n\n“Ah,” said Mrs. Hill.\n\n“Is it true, Peter?”"
    )
    assert speakers(text)[-1] == "anna"


def test_he_and_she_are_found_by_gender() -> None:
    text = (
        "Mrs. Hill met Mr. Stone at the gate.\n\n“You are late,” she said.\n\n"
        "“I walked,” he answered.\n\n“You always walk,” she said."
    )
    assert speakers(text) == ["mrs-hill", "mr-stone", "mrs-hill"]


def test_the_housekeeper_is_the_mrs_umney_who_was_introduced_as_such() -> None:
    text = (
        "This was Mrs. Umney, the housekeeper, who bowed. “Welcome,” said Mrs. Umney.\n\n"
        "“Blood,” replied the old housekeeper, “cannot be removed.”"
    )
    assert speakers(text) == ["mrs-umney"] * 3


def test_his_wife_is_mrs_bennet() -> None:
    text = (
        "“I am sick of him,” said Mr. Bennet.\n\n“My dear Mr. Bennet!” cried his wife.\n\n"
        "Mrs. Bennet left the room."
    )
    assert speakers(text) == ["mr-bennet", "mrs-bennet"]


def test_a_relation_told_by_a_name_is_somebody_else() -> None:
    assert speakers(
        "“A merry Christmas!” cried Scrooge’s nephew.\n\n“Bah!” said Scrooge.\n\n"
        "“Keep it!” said the nephew.\n\n“Good afternoon,” returned the uncle."
    ) == ["scrooges-nephew", "scrooge", "scrooges-nephew", "scrooge"]


def test_mr_bennets_wife_is_mrs_bennet() -> None:
    assert speakers(
        "“You must go,” said Mrs. Bennet.\n\n“Must I?” said Mr. Bennet.\n\n"
        "“Of course,” cried Mr. Bennet’s wife."
    ) == ["mrs-bennet", "mr-bennet", "mrs-bennet"]


def test_a_boy_who_came_in_without_a_name_speaks_for_himself() -> None:
    first = (
        "“What’s to-day?” cried Scrooge, calling to a boy in Sunday clothes.\n\n"
        "“Eh?” returned the boy.\n\n“An intelligent boy!” said Scrooge.\n\n"
        "“It’s there now,” replied the lad."
    )
    assert speakers(first) == ["scrooge", "the-boy", "scrooge", "the-boy"]
    # Whoever is called the boy in the next chapter is the one who is known there.
    second = "Tom was a boy of ten. He ran home.\n\n“Supper!” said the boy."
    named = "“Come in,” said Tom."
    assert speakers(first, f"{second}\n\n{named}")[-2:] == ["tom", "tom"]


def test_the_one_who_acts_is_the_one_who_speaks() -> None:
    text = "“Go,” said Anna.\n\n“No,” said Peter.\n\nPeter looked at the floor. “I cannot.”"
    assert speakers(text)[-1] == "peter"


def test_a_speech_over_several_paragraphs_has_one_speaker() -> None:
    text = "“First,” said Anna, “listen.\n\n“Second, obey.”\n\n“I shall,” said Peter."
    assert speakers(text) == ["anna", "anna", "anna", "peter"]


def test_the_i_of_the_story_is_the_narrator() -> None:
    assert speakers("“Who is there?” I asked.\n\n“A friend,” said Holmes.") == [
        "narrator",
        "holmes",
    ]


def test_a_line_nobody_can_place_is_marked_as_such() -> None:
    (line,) = spoken(read("“Hush!”"))
    assert line.speaker == "unknown"
    assert line.speaker_confidence == 0


@pytest.mark.parametrize(
    "text",
    [
        "A new idea came into her head, and gave her courage to add, “It is late.”",
        "In a moment the noise died away, and nothing was heard to answer, “It is late.”",
        "“It is late,” said a sleepy voice behind her.",
        "“It is late!” And the constant heavy sobbing went on.",
        "“It is late,” said the one who had spoken first.",
    ],
)
def test_things_are_not_entered_as_people(text: str) -> None:
    assert [c.name for c in read(text).cast.characters] == ["Narrator"]


def test_a_description_beside_the_verb_ends_before_the_verb() -> None:
    assert tag_before("The jury all wrote down, and one of them said,") is not None
    names = {c.name for c in read("The jury all wrote, “It is late.”").cast.characters}
    assert names <= {"Narrator", "The jury"}


def test_a_porter_may_speak_without_a_name() -> None:
    assert speakers("“It is late,” said a porter.") == ["a-porter"]
    assert speakers("A woman came up to them, and said, “It is late.”") == ["a-woman"]


def test_people_in_a_list_are_not_one_person() -> None:
    text = (
        "They bowed to the King, the Queen, and Alice. “Rise!” said the King.\n\n"
        "“Off with their heads!” said the Queen."
    )
    assert speakers(text) == ["the-king", "the-queen"]


def test_an_epithet_in_front_of_a_name_makes_no_second_person() -> None:
    text = "“Yes,” said Dorothy.\n\nThe astonished Dorothy looked round. “No!”"
    assert set(speakers(text)) == {"dorothy"}


def test_gender_comes_from_pronouns_where_names_are_silent() -> None:
    text = "Ariel laughed, and tossed her head. “Never!” said Ariel, folding her arms."
    ariel = read(text).cast.get("ariel")
    assert ariel is not None
    assert ariel.design.gender.value is Gender.FEMALE


@pytest.mark.parametrize(
    ("text", "age", "basis"),
    [
        ("Tom was a boy of twelve. “Yes,” said Tom.", 12, Basis.DOCUMENTED),
        ("Tom, who was sixty-three years old, sat. “Yes,” said Tom.", 63, Basis.DOCUMENTED),
        ("Tom was eighty-one. “Yes,” said Tom.", 81, Basis.DOCUMENTED),
        ("Tom was nineteen now, and tall. “Yes,” said Tom.", 19, Basis.DOCUMENTED),
        ("“Yes,” said Tom. He was about twelve years old.", 12, Basis.DOCUMENTED),
        ("Old Tom sat down. He was ninety-one. “Yes,” said Tom.", 91, Basis.DOCUMENTED),
        ("Tom saw Mr. Otis. He was fifty. “Yes,” said Tom.", 35, Basis.DEFAULT),
        ("“Yes,” said Tom. When Tom was sixteen, it rained.", 35, Basis.DEFAULT),
        ("“Yes,” said Tom. It had rained since he was ten.", 35, Basis.DEFAULT),
        ("Tom was one of the best. “Yes,” said Tom.", 35, Basis.DEFAULT),
        ("Tom was ten minutes late. “Yes,” said Tom.", 35, Basis.DEFAULT),
        ("“Yes,” said old Tom.", 70, Basis.INFERRED),
        ("“Yes,” said Tom.", 35, Basis.DEFAULT),
    ],
)
def test_ages(text: str, age: int, basis: Basis) -> None:
    tom = read(text).cast.get("tom")
    assert tom is not None
    assert (tom.design.age.value, tom.design.age.basis) == (age, basis)


# --- Delivery ------------------------------------------------------------------------------


def test_delivery_follows_the_verb_and_what_qualifies_it() -> None:
    text = "“Go away,” whispered Tom.\n\n“I cannot,” she said, with a sigh.\n\n“NEVER”"
    whisper, sigh, capitals = (s.delivery for s in spoken(read(text)))
    assert whisper.loudness is Loudness.WHISPER
    assert whisper.evidence[0].quote == "whispered"
    assert sigh.vocalisations == (Vocalisation.SIGHING,)
    assert sigh.basis is Basis.DOCUMENTED
    assert capitals.loudness is Loudness.SHOUT
    assert capitals.basis is Basis.INFERRED


def test_a_tag_tells_how_a_line_sounds_even_if_not_who_says_it() -> None:
    text = "“Who is there?” said Mr. Otis.\n\n“Run!” she panted.\n\n“Why?” whispered a low voice."
    _, panted, whispered = spoken(read(text))
    assert panted.delivery.basis is Basis.DOCUMENTED
    assert panted.delivery.evidence[0].quote == "panted"
    assert whispered.delivery.loudness is Loudness.WHISPER


def test_a_plain_said_directs_nothing() -> None:
    (line,) = spoken(read("“It rains,” said Tom, who was sadly tired of the whole long business."))
    assert line.delivery.emotion in (Emotion.NEUTRAL, Emotion.SAD)
    (line,) = spoken(read("“It rains,” said Tom."))
    assert line.delivery.basis is Basis.DEFAULT


# --- Sounds ----------------------------------------------------------------------------------


def test_sounds_that_happen_become_cues_at_their_words() -> None:
    text = "A fearful peal of thunder shook them, and the clock struck twelve."
    (script,) = read(text).scripts
    assert [(c.sound, text[c.at : c.until]) for c in script.cues] == [
        ("thunder", "peal of thunder"),
        ("clock striking the hour", "clock struck"),
    ]


@pytest.mark.parametrize(
    "text",
    [
        "There was no peal of thunder.",
        "His voice was like a peal of thunder.",
        "She thought of the clock striking and how the owl would have hooted.",
        "“I heard a peal of thunder,” said Tom.",
        "He had heard a crash, years ago.",
    ],
)
def test_sounds_that_do_not_happen_stay_silent(text: str) -> None:
    (script,) = read(text).scripts
    assert script.cues == ()


def test_rain_runs_behind_its_scene_and_swells_where_it_is_mentioned() -> None:
    text = "The rain fell on the roof. Tom sat still.\n\n* * *\n\nThe sun was out.\n\nTom slept."
    (script,) = read(text).scripts
    wet, dry = script.scenes
    assert [bed.sound for bed in wet.ambience] == ["steady rain"]
    assert dry.ambience == ()
    assert [cue.sound for cue in script.cues] == ["steady rain"]


def test_the_storm_of_last_night_is_over_in_the_morning() -> None:
    text = "The storm raged all that night. The next morning they came down to breakfast."
    (script,) = read(text).scripts
    assert script.scenes[0].ambience == ()


def heard(*chapters: str) -> list[list[tuple[str, list[str]]]]:
    """Setting and backgrounds of every scene, chapter by chapter."""
    return [
        [(scene.setting, [bed.sound for bed in scene.ambience]) for scene in script.scenes]
        for script in read(*chapters).scripts
    ]


def test_a_forest_has_leaves_all_the_time_and_more_of_them_where_they_are_mentioned() -> None:
    first = (
        "The forest of Aldermoor began where the last garden ended. The leaves rustled softly.\n\n"
        "“I am going in,” said Nell."
    )
    second = (
        "A woman burst out of the brambles.\n\n“Into the woods?” said Nell.\n\n"
        "Rain began to fall. Thunder grumbled over the hills."
    )
    third = "The rain had stopped, and somewhere an owl hooted. The leaves rustled at dusk."
    leaves = "wind in the leaves of a forest"
    assert heard(first, second, third) == [
        [("in a forest", [leaves, "birds in a forest"])],
        [
            ("in a forest", [leaves, "birds in a forest"]),
            ("in a forest", [leaves, "steady rain"]),
        ],
        [("in a forest, at night", [leaves, "crickets at night"])],
    ]
    cues = [[cue.sound for cue in script.cues] for script in read(first, second, third).scripts]
    assert cues == [[leaves], ["steady rain", "thunder"], ["owl hooting", leaves]]


@pytest.mark.parametrize(
    ("text", "setting", "sound"),
    [
        ("They walked along the beach.", "by the sea", "waves breaking on the shore"),
        ("He sat in the tavern with his ale.", "in a tavern", "murmuring crowd in a tavern"),
        ("She ran through the crowded streets.", "in a street", "people in a busy street"),
        ("They climbed down into the cave.", "in a cave", "water dripping in a cave"),
        ("They crept through the hall into the library.", "in a large room", ""),
        ("They rode over the moor. The heather and the rocks were grey.", "in open country",
         "wind over open country"),
    ],
)  # fmt: skip
def test_places_bring_their_own_background(text: str, setting: str, sound: str) -> None:
    ((found, sounds),) = heard(text)[0]
    assert (found, sounds[:1]) == (setting, [sound] if sound else [])


@pytest.mark.parametrize(
    "text",
    [
        "He thought of the forest and its trees.",
        "It was as if the whole forest had turned over in its sleep.",
        "He had once been in the forest.",
        "She lifted the box, which was made of wood. A wood-pigeon looked on.",
        "There was a sea of faces.",
        "“My aunt lives by the sea,” said Tom.",
        "The church clock was slow.",
    ],
)
def test_a_place_that_is_only_mentioned_is_not_where_we_are(text: str) -> None:
    assert heard(text) == [[("", [])]]


def test_going_indoors_changes_the_room_and_puts_the_rain_on_the_windows() -> None:
    text = (
        "They walked through the forest among the trees.\n\nIt was raining hard.\n\n"
        "They came into the kitchen and shut the door."
    )
    assert heard(text)[0][-1] == ("in a room", ["rain on the windows"])
    script = read(text).scripts[0]
    assert [scene.room.value for scene in script.scenes] == ["outdoors", "outdoors", "small_room"]


def test_a_background_says_why_it_is_there() -> None:
    (script,) = read("They walked through the forest. The rain poured down.").scripts
    leaves, rain = script.scenes[0].ambience
    assert (leaves.basis, leaves.reason) == (Basis.INFERRED, "The scene is set in a forest.")
    assert leaves.evidence[0].quote == "forest"
    assert (rain.basis, rain.evidence[0].quote) == (Basis.DOCUMENTED, "rain poured")


def test_a_new_day_forgets_the_place_unless_it_is_still_there() -> None:
    text = "They slept in the forest.\n\nThe next morning he bought a hat."
    assert heard(text)[0][-1] == ("", [])
    text = "They slept in the forest.\n\nThe next morning the trees were white."
    assert heard(text)[0][-1][0] == "in a forest"


# --- The whole --------------------------------------------------------------------------------


def test_only_the_chapters_asked_for_get_a_script_but_all_are_read() -> None:
    book = book_of("“I am Anna,” said Miss Anna Hill.", "“Good day,” said Anna.")
    analysis = analyse_book(book, None, chapters=[1])
    assert [script.chapter for script in analysis.scripts] == [1]
    assert analysis.scripts[0].segments[0].speaker == "miss-anna-hill"


def test_a_book_without_speech_has_a_narrator_and_nobody_else() -> None:
    analysis = read("Nothing happened.\n\nThen it happened again.")
    assert [c.id for c in analysis.cast.characters] == ["narrator"]
    assert analysis.cast.characters[0].line_count == 2
