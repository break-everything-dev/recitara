"""Casting on paper: what we make of a character sketch, and whether we can defend it."""

import pytest

from recitara.casting import design_voice
from recitara.domain.book import SourceRef, Span
from recitara.domain.cast import Character, CharacterRole, Trait, VoicePhase
from recitara.domain.evidence import Attributed, Basis, Evidence
from recitara.domain.voice import Gender, Timbre, VoiceDesign

QUOTE = Evidence(
    quote="in the same low, mysterious voice",
    span=Span(chapter=0, start=10, end=43),
    source=SourceRef(file="book.txt", line=210),
)
ATTRIBUTES = ("gender", "age", "pitch", "pace", "energy", "timbre", "accent")


def trait(attribute: str, value: str) -> Trait:
    detail = Attributed(value=value, basis=Basis.DOCUMENTED, confidence=0.9, evidence=(QUOTE,))
    return Trait(attribute=attribute, detail=detail)


def person(name: str, summary: str = "", *traits: Trait, **more: object) -> Character:
    character = Character(id=name.lower().replace(" ", "-").replace(".", ""), name=name)
    return character.model_copy(update={"summary": summary, "traits": traits, **more})


def design_of(name: str, summary: str = "", *traits: Trait, **more: object) -> VoiceDesign:
    return design_voice(person(name, summary, *traits, **more)).design


def test_a_grandmother_who_talks_like_an_oracle_does_not_sound_like_a_doll() -> None:
    design = design_of("Granny Umney", "A grandmother.", trait("speech style", "like an oracle"))
    assert design.gender.value is Gender.FEMALE
    assert design.age.value >= 65
    assert design.pitch.value < 0
    assert design.pace.value < 0.9
    assert Timbre.DARK in design.timbre.value
    assert not {Timbre.BRIGHT, Timbre.SHRILL} & set(design.timbre.value)
    assert "like an oracle" in design.description


def test_reasons_quote_what_they_rest_on() -> None:
    design = design_of(
        "Mrs. Umney",
        "The elderly housekeeper.",
        trait("speech style", "in a low, mysterious voice"),
    )
    assert design.pitch.basis is Basis.INFERRED
    assert "‘in a low, mysterious voice’ (speech style)" in design.pitch.reason
    assert design.pitch.evidence == (QUOTE,)
    assert "elderly housekeeper" in design.age.reason


def test_what_the_book_or_the_user_says_is_never_touched() -> None:
    settled = VoiceDesign(
        gender=Attributed(value=Gender.MALE, basis=Basis.USER),
        age=Attributed(value=30, basis=Basis.DOCUMENTED, evidence=(QUOTE,)),
        pitch=Attributed(value=0.9, basis=Basis.INFERRED, reason="analysis"),
        timbre=Attributed(value=(Timbre.NASAL,), basis=Basis.USER),
        description="As the user wrote it.",
    )
    character = person("Mrs. Umney", "An old woman with a deep voice.", design=settled)
    design = design_voice(character).design
    for name in ("gender", "age", "pitch", "timbre", "description"):
        assert getattr(design, name) == getattr(settled, name)
    assert design.pace.basis is Basis.INFERRED


@pytest.mark.parametrize(
    ("name", "summary", "gender", "ages"),
    [
        ("Virginia", "A little girl of fifteen, lithe as a fawn.", Gender.FEMALE, (15, 15)),
        ("Angus", "A gamekeeper in his fifties; he drinks.", Gender.MALE, (50, 59)),
        ("Tiny Tim", "A small boy with a crutch.", Gender.MALE, (6, 12)),
        ("Mr. Otis", "The American Minister, father of the twins.", Gender.MALE, (40, 60)),
        ("Mrs. Otis", "A handsome, middle-aged woman.", Gender.FEMALE, (42, 55)),
        ("Lucretia", "Mother of Virginia, a girl of fifteen.", Gender.FEMALE, (35, 50)),
        ("Mr. Hiram", "The American Minister, about sixty-two.", Gender.MALE, (62, 62)),
        ("Old Joe", "", Gender.MALE, (65, 80)),
        ("Miss Stilton", "", Gender.FEMALE, (18, 35)),
        ("The Duke of Cheshire", "A young suitor of Virginia.", Gender.MALE, (18, 27)),
        ("Matilda", "The wife of the old Duke of York.", Gender.FEMALE, (30, 50)),
        ("The ghost", "Three hundred years old; his chains rattle.", Gender.MALE, (55, 90)),
    ],
)
def test_works_out_who_is_speaking(
    name: str, summary: str, gender: Gender, ages: tuple[int, int]
) -> None:
    design = design_of(name, summary)
    assert design.gender.value is gender
    assert ages[0] <= design.age.value <= ages[1]


@pytest.mark.parametrize(
    ("said", "age"),
    [
        ("Old Barnaby Tarrow was eighty-one and leaned on his stick", 81),
        ("She was nineteen now.", 19),
        ("He was ninety-one", 91),
        ("He was about twelve years old", 12),
        ("She had just turned forty.", 40),
        ("There were about twelve chairs; she was one of three", None),
    ],
)
def test_ages_in_plain_words(said: str, age: int | None) -> None:
    stated = design_of("Somebody", "", trait("description", said)).age
    assert stated.value == age if age else stated.confidence < 0.5


def test_a_stated_age_is_taken_at_its_word() -> None:
    assert design_of("Virginia", "", trait("age", "fifteen")).age.value == 15


def test_other_people_in_the_summary_do_not_colour_the_voice() -> None:
    summary = "The housekeeper, who warns the young American of the ghost in the deep cellar."
    design = design_of("Mrs. Umney", summary)
    assert design.age.value > 45
    assert design.accent.value == ""
    assert not {Timbre.HOLLOW, Timbre.DARK} & set(design.timbre.value)


def test_denied_traits_do_not_count() -> None:
    shy = design_of("Ann", "Shy.")
    bold = design_of("Ann", "Not at all shy.")
    assert Timbre.SOFT in shy.timbre.value
    assert Timbre.SOFT not in bold.timbre.value


def test_children_are_livelier_and_the_old_slower() -> None:
    child, old = design_of("A", "A child."), design_of("A", "An old man.")
    assert child.energy.value > old.energy.value
    assert child.pace.value > old.pace.value


def test_an_unknown_speaker_gets_a_complete_design_that_admits_it() -> None:
    design = design_of("A Voice")
    assert design.gender.value is Gender.NEUTRAL
    assert "does not say" in design.gender.reason
    assert design.gender.confidence < 0.5
    assert all(getattr(design, name).reason for name in ATTRIBUTES)
    assert design.description


def test_nameless_servants_do_not_all_sound_alike() -> None:
    servants = [design_of(f"Servant {letter}") for letter in "ABCDEFGH"]
    assert len({(d.age.value, d.pitch.value, d.timbre.value) for d in servants}) >= 6


def test_the_narrator_is_a_warm_adult_unless_the_book_wants_otherwise() -> None:
    plain = design_of("Narrator", role=CharacterRole.NARRATOR)
    assert Timbre.WARM in plain.timbre.value
    assert 30 <= plain.age.value <= 60
    grim = design_of("Narrator", "", trait("voice", "grim and gruff"), role=CharacterRole.NARRATOR)
    assert Timbre.GRAVELLY in grim.timbre.value


def test_the_description_is_about_the_voice_only() -> None:
    description = design_of("Mrs. Umney", "An elderly housekeeper who faints.").description
    assert "elderly woman" in description
    assert "Umney" not in description
    assert "faint" not in description


def test_a_life_in_phases() -> None:
    phases = (
        VoicePhase(label="as a little girl", chapter=0, paragraph=0, design=VoiceDesign()),
        VoicePhase(
            label="at the end of her life",
            chapter=9,
            paragraph=0,
            design=VoiceDesign(age=Attributed(value=84, basis=Basis.DOCUMENTED)),
        ),
    )
    character = design_voice(person("Jane", "A Scottish teacher.", phases=phases))
    young, old = (phase.design for phase in character.phases)
    assert young.age.value < 13
    assert old.age.value == 84
    assert old.pace.value < young.pace.value
    assert young.gender.value is old.gender.value is Gender.FEMALE
    assert young.accent.value == old.accent.value == "en-GB (Scottish)"


def test_designing_twice_changes_nothing() -> None:
    once = design_voice(person("Mrs. Umney", "An old woman."))
    assert design_voice(once) == once
