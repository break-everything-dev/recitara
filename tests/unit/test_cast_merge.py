"""The next book in a series: who is back, and do they still sound the same?"""

import pytest

from recitara.casting import merge_cast
from recitara.contract.casts import MergeAction, MergeEntry
from recitara.domain.book import SourceRef, Span
from recitara.domain.cast import Cast, Character, SeriesWord, Trait, VoicePhase
from recitara.domain.evidence import Attributed, Basis, Evidence
from recitara.domain.voice import EngineVoice, Gender, VoiceDesign

QUOTE = Evidence(
    quote="a girl of fifteen",
    span=Span(chapter=0, start=0, end=17),
    source=SourceRef(file="one.txt", line=9),
)


def design(age: int | None = None, gender: Gender | None = None) -> VoiceDesign:
    known: dict[str, object] = {}
    if age is not None:
        known["age"] = Attributed(value=age, basis=Basis.DOCUMENTED, evidence=(QUOTE,))
    if gender is not None:
        known["gender"] = Attributed(value=gender, basis=Basis.DOCUMENTED)
    return VoiceDesign().model_copy(update=known)


def someone(name: str, voice: str = "", **more: object) -> Character:
    voices = {"e": EngineVoice(engine="e", params={"id": voice})} if voice else {}
    slug = name.lower().replace(" ", "-").replace(".", "")
    return Character(id=slug, name=name, voices=voices).model_copy(update=more)


def merge(here: list[Character], earlier: list[Character]) -> tuple[Cast, dict[str, MergeEntry]]:
    cast, report = merge_cast(
        Cast(title="Two", characters=tuple(here)),
        Cast(title="One", series="Saga", characters=tuple(earlier)),
    )
    return cast, {entry.name: entry for entry in report.entries}


def voice_of(cast: Cast, name: str) -> str:
    character = next(c for c in cast.characters if c.name == name)
    return str(character.voices["e"].params["id"]) if character.voices else ""


@pytest.mark.parametrize(
    ("here", "earlier"),
    [
        (someone("Virginia"), someone("Virginia")),
        (someone("Mrs. Otis"), someone("Lucretia Otis", aliases=("Mrs Otis",))),
        (someone("Mrs. Otis"), someone("Lucretia Otis", design=design(gender=Gender.FEMALE))),
        (someone("Dr. John Watson"), someone("Watson")),
        (someone("The Duke", id="cecil"), someone("Cecil")),
    ],
)
def test_the_same_person_keeps_the_voice(here: Character, earlier: Character) -> None:
    cast, report = merge(
        [here], [earlier.model_copy(update={"voices": someone("x", "old").voices})]
    )
    assert voice_of(cast, here.name) == "old"
    assert report[here.name].action is MergeAction.REUSED
    assert report[here.name].matched_with == earlier.name


@pytest.mark.parametrize(
    ("here", "earlier"),
    [
        (someone("Mrs. Otis"), someone("Mr. Otis", "old")),
        (someone("Virginia Otis"), someone("Lucretia Otis", "old")),
        (someone("Mr. Brown"), someone("Mr. Browning", "old")),
    ],
)
def test_similar_names_are_not_the_same_person(here: Character, earlier: Character) -> None:
    cast, report = merge([here], [earlier])
    assert voice_of(cast, here.name) == ""
    assert report[here.name].action is MergeAction.ADDED


def test_an_ambiguous_name_is_left_to_the_user() -> None:
    sisters = [
        someone(f"{first} Otis", first, design=design(gender=Gender.FEMALE))
        for first in ("Virginia", "Lucretia")
    ]
    cast, report = merge([someone("Miss Otis")], sisters)
    assert voice_of(cast, "Miss Otis") == ""
    assert "Virginia Otis or Lucretia Otis" in report["Miss Otis"].note


def test_two_people_here_cannot_both_be_one_from_before() -> None:
    cast, _ = merge([someone("Mr. Otis"), someone("Washington Otis")], [someone("Otis", "old")])
    assert [voice_of(cast, c.name) for c in cast.characters] == ["", ""]


def test_reuse_switched_off_keeps_the_person_but_not_the_voice() -> None:
    before = someone("Mrs. Umney", "old", reuse_voice=False, aliases=("the housekeeper",))
    cast, report = merge([someone("Mrs. Umney")], [before])
    assert voice_of(cast, "Mrs. Umney") == ""
    assert "the housekeeper" in cast.characters[0].aliases
    assert not cast.characters[0].reuse_voice
    assert report["Mrs. Umney"].action is MergeAction.NEW_VOICE


def test_somebody_who_has_clearly_aged_is_flagged() -> None:
    before = someone("Jane", "child", design=design(5, Gender.FEMALE))
    cast, report = merge([someone("Jane", design=design(50))], [before])
    assert voice_of(cast, "Jane") == ""
    assert report["Jane"].action is MergeAction.NEW_VOICE
    assert "About 5 years old in the earlier book and about 50 here" in report["Jane"].note
    assert cast.characters[0].design.gender.value is Gender.FEMALE
    assert cast.characters[0].design.age.value == 50


def test_a_few_years_make_no_difference_to_an_adult() -> None:
    before = someone("Jane", "old", design=design(40))
    cast, _ = merge([someone("Jane", design=design(47))], [before])
    assert voice_of(cast, "Jane") == "old"


def test_a_guessed_age_is_no_reason_to_change_a_voice() -> None:
    guess = Attributed(value=24, basis=Basis.INFERRED, confidence=0.35, reason="‘Miss’")
    before = someone("Miss Jane", "old", design=design().model_copy(update={"age": guess}))
    cast, _ = merge([someone("Miss Jane", design=design(50))], [before])
    assert voice_of(cast, "Miss Jane") == "old"


def test_from_a_life_in_phases_the_one_of_the_right_age_is_taken() -> None:
    phases = tuple(
        VoicePhase(
            label=f"at {age}",
            chapter=n,
            paragraph=0,
            design=design(age),
            voices=someone("x", str(age)).voices,
        )
        for n, age in enumerate((8, 30, 70))
    )
    before = someone("Jane", "usual", design=design(30), phases=phases)
    cast, report = merge([someone("Jane", design=design(66))], [before])
    assert voice_of(cast, "Jane") == "70"
    assert "at 70" in report["Jane"].note
    assert cast.characters[0].phases == ()


def test_a_returning_voice_is_heard_in_the_stages_of_life_it_fits() -> None:
    phases = tuple(
        VoicePhase(
            label=str(age),
            chapter=n,
            paragraph=0,
            design=design(age),
            voices=someone("x", "new").voices,
        )
        for n, age in enumerate((7, 31, 80))
    )
    here = someone("Ann", "new", design=design(31), phases=phases)
    cast, report = merge([here], [someone("Ann", "old", design=design(30))])
    assert report["Ann"].action is MergeAction.REUSED
    girl, woman, old = (phase.voices for phase in cast.characters[0].phases)
    assert woman["e"].params["id"] == "old"
    assert girl == old == {}


def test_nobody_inherits_the_job_of_telling_the_story() -> None:
    watson = Cast(title="One", characters=(someone("Watson", "old"),), narrator_is="watson")
    empty, _ = merge_cast(Cast(), watson)
    known, _ = merge_cast(Cast(characters=(someone("Watson"),)), watson)
    assert empty.narrator_is is None
    assert known.narrator_is is None


def test_a_voice_the_user_chose_for_this_book_stays() -> None:
    cast, report = merge([someone("Jane", "mine", voice_locked=True)], [someone("Jane", "old")])
    assert voice_of(cast, "Jane") == "mine"
    assert report["Jane"].action is MergeAction.KEPT


def test_evidence_from_another_book_is_not_passed_off_as_this_ones() -> None:
    trait = Trait(
        attribute="age",
        detail=Attributed(value="fifteen", basis=Basis.DOCUMENTED, evidence=(QUOTE,)),
    )
    before = someone("Jane", "old", design=design(15), traits=(trait,), line_count=99)
    cast, _ = merge([someone("Jane", line_count=3)], [before])
    jane = cast.characters[0]
    assert jane.line_count == 3
    for claim in (jane.design.age, jane.traits[0].detail):
        assert claim.basis is Basis.INFERRED
        assert claim.evidence == ()
        assert "“One”: ‘a girl of fifteen’" in claim.reason


def test_absent_characters_are_reported_but_not_added() -> None:
    cast, report = merge([someone("Jane")], [someone("Jane", "old"), someone("Ghost", "boo")])
    assert [c.name for c in cast.characters] == ["Jane"]
    assert report["Ghost"].action is MergeAction.KEPT
    assert "does not appear" in report["Ghost"].note.lower()
    assert cast.series == "Saga"


def test_an_unread_book_takes_the_whole_cast_as_a_starting_point() -> None:
    before = someone("Jane", "old", line_count=7)
    cast, _ = merge([], [before, someone("Ghost", "boo", reuse_voice=False)])
    assert voice_of(cast, "Jane") == "old"
    assert voice_of(cast, "Ghost") == ""
    assert cast.characters[0].line_count == 0


def test_a_returning_character_gets_their_voice_back_from_a_stand_in() -> None:
    cast, report = merge([someone("Jane"), someone("Cook", "old")], [someone("Jane", "old")])
    assert voice_of(cast, "Jane") == "old"
    assert voice_of(cast, "Cook") == ""
    assert "Needs another voice" in report["Cook"].note


def test_names_are_said_in_the_next_book_as_they_were_in_the_last() -> None:
    def said(ipa: str) -> SeriesWord:
        return SeriesWord(written="Kvasir", said=Attributed(value=ipa))

    earlier = Cast(title="One", characters=(someone("Ann"),), words=(said("ˈkvɑːsɪər"),))
    for here in (Cast(), Cast(characters=(someone("Ann"),))):
        assert merge_cast(here, earlier)[0].words == earlier.words
    decided = Cast(characters=(someone("Ann"),), words=(said("ˈkvoʊði"),))
    assert merge_cast(decided, earlier)[0].words == decided.words
