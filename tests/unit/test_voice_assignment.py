"""Who gets which voice, who chooses first and who keeps theirs."""

from casting_fakes import BlendingEngine

from recitara.casting import assign_voices
from recitara.domain.cast import Cast, Character, CharacterRole, VoicePhase
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.voice import EngineVoice, Gender, VoiceDesign


def design(age: int = 30, gender: Gender = Gender.FEMALE) -> VoiceDesign:
    return VoiceDesign(gender=Attributed(value=gender, basis=Basis.USER), age=Attributed(value=age))


def someone(name: str, role: CharacterRole, lines: int = 0, age: int = 30) -> Character:
    return Character(id=name, name=name, role=role, line_count=lines, design=design(age))


CAST = Cast(
    characters=(
        someone("maid", CharacterRole.MINOR, 2, age=21),
        someone("aunt", CharacterRole.SUPPORTING, 10, age=22),
        someone("ghost", CharacterRole.SUPPORTING, 90, age=23),
        someone("heroine", CharacterRole.MAIN, 50, age=24),
        someone("narrator", CharacterRole.NARRATOR, age=25),
    )
)


def voice(cast: Cast, name: str) -> EngineVoice:
    character = cast.get(name)
    assert character is not None
    return character.voices["fake"]


def test_the_most_important_choose_first() -> None:
    engine = BlendingEngine()
    assign_voices(CAST, engine)
    assert engine.asked_for == [25, 24, 23, 22, 21]


def test_everyone_sounds_different() -> None:
    cast = assign_voices(CAST, BlendingEngine(), seed=3)
    assert len({voice(cast, c.id).label for c in cast.characters}) == len(cast.characters)


def test_the_same_seed_gives_the_same_voices_and_another_seed_others() -> None:
    first, again, other = (assign_voices(CAST, BlendingEngine(), seed=s) for s in (1, 1, 2))
    assert first == again
    assert first != other


def test_existing_voices_are_kept_and_not_given_away_again() -> None:
    before = assign_voices(CAST, BlendingEngine())
    newcomer = someone("cook", CharacterRole.MAIN)
    after = assign_voices(before.replace(newcomer), BlendingEngine())
    assert after.characters[:-1] == before.characters
    assert voice(after, "cook").label not in {voice(before, c.id).label for c in before.characters}


def test_forcing_one_character_gives_a_voice_unlike_the_old_one() -> None:
    before = assign_voices(CAST, BlendingEngine())
    after = assign_voices(before, BlendingEngine(), only={"ghost"}, force=True)
    assert voice(after, "ghost").label != voice(before, "ghost").label
    assert voice(after, "aunt") == voice(before, "aunt")


def test_a_locked_voice_survives_even_force() -> None:
    before = assign_voices(CAST, BlendingEngine())
    ghost = before.get("ghost")
    assert ghost is not None
    locked = before.replace(ghost.model_copy(update={"voice_locked": True}))
    after = assign_voices(locked, BlendingEngine(), seed=5, force=True)
    assert voice(after, "ghost") == voice(before, "ghost")
    others = [voice(after, c.id).label for c in after.characters if c.id != "ghost"]
    assert voice(after, "ghost").label not in others


def test_a_first_person_narrator_needs_no_voice_and_the_teller_goes_first() -> None:
    engine = BlendingEngine()
    cast = assign_voices(CAST.model_copy(update={"narrator_is": "aunt"}), engine)
    narrator = cast.get("narrator")
    assert narrator is not None
    assert not narrator.voices
    assert engine.asked_for[0] == 22


def test_people_without_lines_stand_in_nobodys_way() -> None:
    silent = tuple(someone(f"extra{n}", CharacterRole.MAIN) for n in range(5))
    cast = CAST.model_copy(update={"characters": (*silent, *CAST.characters)})
    alone = assign_voices(CAST, BlendingEngine())
    crowded = assign_voices(cast, BlendingEngine())
    for character in CAST.characters:
        assert voice(crowded, character.id) == voice(alone, character.id)
    assert all("fake" in character.voices for character in crowded.characters)
    late = crowded.replace(someone("late", CharacterRole.MAIN, 30))
    speaking = {voice(alone, character.id).label for character in CAST.characters}
    assert voice(assign_voices(late, BlendingEngine()), "late").label not in speaking


def test_phases_of_one_life_are_different_but_related() -> None:
    phases = tuple(
        VoicePhase(label=str(age), chapter=n, paragraph=0, design=design(age))
        for n, age in enumerate((6, 80))
    )
    jane = someone("jane", CharacterRole.MAIN).model_copy(update={"phases": phases})
    cast = assign_voices(Cast(characters=(jane, *CAST.characters)), BlendingEngine())
    usual = voice(cast, "jane")
    child, old = (phase.voices["fake"] for phase in cast.characters[0].phases)
    assert child.shaping.formant_semitones > usual.shaping.formant_semitones
    assert old.shaping.formant_semitones < usual.shaping.formant_semitones
    own, childs = usual.params["blend"], child.params["blend"]
    assert isinstance(own, dict)
    assert isinstance(childs, dict)
    assert set(own) <= set(childs)
    assert abs(sum(float(str(weight)) for weight in childs.values()) - 1) < 0.01
