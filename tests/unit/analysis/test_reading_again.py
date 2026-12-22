"""Reading the same book again: free, and without forgetting what happened in between."""

import re
from pathlib import Path
from typing import Any

import pytest
from analysis_books import book_of
from analysis_models import ScriptedModel, SilentModel

from recitara.analysis import Analysis, analyse_book, with_line_counts
from recitara.analysis.answers import LineNotes, MergeNotes, PeopleNotes, VoiceNotes
from recitara.domain.book import Book
from recitara.domain.cast import Cast, Character, VoicePhase
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.voice import EngineVoice, Gender, VoiceDesign

SCENE = (
    "“Who is there?” said Tom Hill, and he looked at the sky for a while.\n\n"
    "“Only me,” said Mrs. Hill, who went on with her work.\n\n“Come in.”\n\n"
    "The old gardener said nothing. “A letter!” cried somebody."
)
CHAPTER = "\n\n".join([SCENE] * 12)
VOICE = {"piper": EngineVoice(engine="piper", params={"speaker": 7})}


def people(prompt: str) -> dict[str, Any]:
    """Notes that differ from part to part, as they do in life."""
    first = int(re.findall(r"^\[(\d+)\]", prompt, re.M)[0])
    seen = {"about": "manner", "learnt": "calm", "quote": "said nothing", "paragraph": first + 3}
    tom = {"name": "Tom Hill" if first == 1 else "the boy Tom", "gender": "male"}
    gardener = {"name": "The old gardener", "speaks": False, "observations": [seen]}
    return {"people": [gardener, tom, {"name": "Mrs. Hill", "aliases": ["mother"]}]}


def merge(prompt: str) -> dict[str, Any]:
    toms = [int(n) for n in re.findall(r"^(\d+)\. (?:Tom Hill|the boy Tom)", prompt, re.M)]
    return {"people": [{"name": "Tom Hill", "entries": toms}]}


def voices(prompt: str) -> dict[str, Any]:
    ids = re.findall(r"^### (\S+)$", prompt, re.M)
    return {"voices": [{"id": i, "summary": f"{i} lives here."} for i in ids]}


def lines(prompt: str) -> dict[str, Any]:
    letters = re.findall(r"^(\d+) SPEECH “A letter!”", prompt, re.M)
    postman = {"name": "The postman", "gender": "male"}
    labels = [{"number": int(n), "speaker": "The postman", "confidence": 0.9} for n in letters]
    return {"new_speakers": [] if "postman" in prompt else [postman], "lines": labels}


def model(context_tokens: int) -> ScriptedModel:
    return ScriptedModel(
        {PeopleNotes: [people], MergeNotes: [merge], VoiceNotes: [voices], LineNotes: [lines]},
        context_tokens=context_tokens,
    )


def silent(context_tokens: int) -> Any:
    listener = SilentModel()
    listener.context_tokens = context_tokens
    return listener


def as_casting_leaves_it(cast: Cast) -> Cast:
    """Ages nobody knew are filled in, and everybody has a voice."""
    age = Attributed(value=39, basis=Basis.INFERRED, reason="A guess.")
    return cast.model_copy(
        update={
            "characters": tuple(
                c.model_copy(
                    update={"design": c.design.model_copy(update={"age": age}), "voices": VOICE}
                )
                for c in cast.characters
            )
        }
    )


@pytest.fixture
def book() -> Book:
    return book_of(CHAPTER, CHAPTER)


@pytest.mark.parametrize("context_tokens", [100_000, 5_000])
def test_a_second_reading_asks_nothing_and_changes_nothing(
    book: Book, tmp_path: Path, context_tokens: int
) -> None:
    asked = model(context_tokens)
    first = analyse_book(book, asked, cache_dir=tmp_path)
    assert {c.id for c in first.cast.characters} >= {"tom-hill", "mrs-hill", "the-postman"}
    cast = as_casting_leaves_it(first.cast)
    again = analyse_book(book, silent(context_tokens), existing_cast=cast, cache_dir=tmp_path)
    assert again.cast == cast
    assert again.scripts == first.scripts


def read_again(book: Book, cache: Path, change: Any, **options: Any) -> tuple[Analysis, Analysis]:
    first = analyse_book(book, model(100_000), cache_dir=cache)
    known = change(as_casting_leaves_it(first.cast))
    return first, analyse_book(
        book, silent(100_000), existing_cast=known, cache_dir=cache, **options
    )


def test_one_chapter_can_be_read_again_for_free(book: Book, tmp_path: Path) -> None:
    first, again = read_again(book, tmp_path, lambda cast: cast, chapters=[1])
    assert again.scripts == first.scripts[1:]
    whole = with_line_counts(again.cast, [first.scripts[0], *again.scripts])
    assert whole == as_casting_leaves_it(first.cast)


def test_a_new_name_and_gender_given_by_the_user_stay(book: Book, tmp_path: Path) -> None:
    def change(cast: Cast) -> Cast:
        hill = cast.get("mrs-hill")
        assert hill is not None
        male = Attributed(value=Gender.MALE, basis=Basis.USER)
        design = hill.design.model_copy(update={"gender": male})
        return cast.replace(hill.model_copy(update={"name": "The Judge", "design": design}))

    _, again = read_again(book, tmp_path, change)
    judge = again.cast.get("mrs-hill")
    assert judge is not None
    assert judge.name == "The Judge"
    assert judge.design.gender.value is Gender.MALE
    assert len([c for c in again.cast.characters if "Hill" in " ".join((c.name, *c.aliases))]) == 2


def test_people_the_user_has_joined_stay_one(book: Book, tmp_path: Path) -> None:
    def change(cast: Cast) -> Cast:
        tom, postman = cast.get("tom-hill"), cast.get("the-postman")
        assert tom is not None
        assert postman is not None
        rest = tuple(c for c in cast.characters if c.id not in ("tom-hill", "the-postman"))
        joined = tom.model_copy(
            update={"aliases": (*tom.aliases, postman.name), "summary": "Both."}
        )
        return cast.model_copy(update={"characters": (*rest, joined)})

    first, again = read_again(book, tmp_path, change)
    assert again.cast.get("the-postman") is None
    tom = again.cast.get("tom-hill")
    assert tom is not None
    assert tom.summary == "Both."
    before = {c.id: c.line_count for c in first.cast.characters}
    assert tom.line_count == before["tom-hill"] + before["the-postman"]


def test_whoever_never_speaks_in_the_chapters_read_is_left_out(book: Book) -> None:
    ids = [c.id for c in analyse_book(book, model(100_000), chapters=[0]).cast.characters]
    assert "the-old-gardener" not in ids
    assert "tom-hill" in ids


# --- Stages of life --------------------------------------------------------------------------


def stage(label: str, age: int, basis: Basis = Basis.INFERRED, paragraph: int = 0) -> VoicePhase:
    design = VoiceDesign(age=Attributed(value=age, basis=basis))
    return VoicePhase(label=label, chapter=0, paragraph=paragraph, design=design, voices=VOICE)


def after_new_reading(**known: Any) -> tuple[VoicePhase, ...]:
    """What becomes of Tom's stages when a reading finds him at eight and at seventy."""
    notes = [
        {"label": "boy", "paragraph": 1, "age": 8, "energy": 0.5, "observations": [1]},
        {"label": "old", "paragraph": 2, "age": 70, "energy": 0.5, "observations": [1]},
    ]
    seen = {"about": "age", "learnt": "old", "quote": "for a while", "paragraph": 1}
    asked = ScriptedModel(
        {
            PeopleNotes: [{"people": [{"name": "Tom Hill", "observations": [seen]}]}],
            VoiceNotes: [{"voices": [{"id": "tom-hill", "stages": notes}]}],
        }
    )
    tom = Character(id="tom-hill", name="Tom Hill", line_count=1, **known)
    cast = analyse_book(book_of(SCENE), asked, existing_cast=Cast(characters=(tom,))).cast
    found = cast.get("tom-hill")
    assert found is not None
    return found.phases


def test_stages_the_user_touched_are_never_replaced() -> None:
    mine = (stage("mine", 30, Basis.USER),)
    assert after_new_reading(phases=mine) == mine
    moved = (stage("as I like it", 8, paragraph=3),)
    assert after_new_reading(phases=moved, phases_edited=True) == moved
    assert after_new_reading(phases=(), phases_edited=True) == ()


def test_new_stages_replace_untouched_ones_but_voices_that_still_fit_stay() -> None:
    boy, old = after_new_reading(phases=(stage("child", 8), stage("grown", 40, paragraph=1)))
    assert (boy.label, boy.design.age.value, boy.voices) == ("boy", 8, VOICE)
    assert (old.label, old.design.age.value, old.voices) == ("old", 70, {})


# --- A cast from another book ------------------------------------------------------------------


def earlier(*characters: Character) -> Cast:
    return Cast(title="The first book", characters=characters)


def test_somebody_from_another_book_is_recognised_by_name_without_asking(book: Book) -> None:
    asked = model(100_000)
    tom = Character(id="our-tom", name="Thomas Hill", aliases=("Tom Hill",), voices=VOICE)
    analysis = analyse_book(book, asked, existing_cast=earlier(tom))
    found = analysis.cast.get("our-tom")
    assert found is not None
    assert found.line_count > 0
    assert found.voices == VOICE
    assert asked.prompts(MergeNotes) == []


def test_the_model_is_asked_once_who_returns_under_another_name(book: Book, tmp_path: Path) -> None:
    def who_returns(prompt: str) -> dict[str, Any]:
        numbers = dict(re.findall(r"^(\d+)\. (Captain Flint|The postman|Mrs\. Hill)", prompt, re.M))
        by_name = {name: int(number) for number, name in numbers.items()}
        return {
            "people": [
                {"name": "x", "entries": [by_name["Captain Flint"], by_name["Mrs. Hill"]]},
            ]
        }

    asked = model(100_000)
    asked = ScriptedModel(
        {
            PeopleNotes: [people],
            MergeNotes: [who_returns],
            VoiceNotes: [voices],
            LineNotes: [lines],
        }
    )
    flint = Character(id="captain-flint", name="Captain Flint", voices=VOICE)
    parrot = Character(id="the-stranger", name="The stranger")
    cast = analyse_book(book, asked, existing_cast=earlier(flint, parrot), cache_dir=tmp_path).cast
    assert len(asked.prompts(MergeNotes)) == 1
    returned = cast.get("captain-flint")
    assert returned is not None
    assert "Mrs. Hill" in returned.aliases
    assert cast.get("mrs-hill") is None
    assert cast.get("the-stranger") == parrot
    analyse_book(book, silent(100_000), existing_cast=cast, cache_dir=tmp_path)


def test_the_stranger_of_the_last_book_is_not_the_stranger_of_this_one() -> None:
    tale = book_of("“Good day,” said the stranger.\n\n“Good day,” said Tom.")
    notes = {"people": [{"name": "The stranger", "gender": "male"}, {"name": "Tom"}]}
    old = Character(id="the-stranger", name="The stranger", voices=VOICE)
    asked = ScriptedModel(
        {PeopleNotes: [notes], LineNotes: [{"lines": [{"number": 0, "speaker": "the-stranger"}]}]}
    )
    analysis = analyse_book(tale, asked, existing_cast=earlier(old))
    assert analysis.cast.get("the-stranger") == old
    assert analysis.scripts[0].segments[0].speaker == "the-stranger-2"
    # The next reading must not confuse them either.
    again = analyse_book(tale, asked, existing_cast=analysis.cast)
    assert again.cast == analysis.cast
