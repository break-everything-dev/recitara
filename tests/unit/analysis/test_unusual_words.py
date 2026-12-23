"""The list of names and unusual words: found by rule, answered by a model, never invented."""

from typing import Any

from analysis_books import book_of
from analysis_models import ScriptedModel, SilentModel, unusable

from recitara.analysis.words import list_words
from recitara.analysis.words.answers import PlaceNotes, WordNotes
from recitara.domain.cast import Cast, Character
from recitara.domain.evidence import Basis
from recitara.domain.pronunciation import WordKind, WordList

STORY = (
    "Siobhán Kvasir came to Aveley. “Shh,” said Siobhán. Mr. Kvasir’s dog barked.",
    "Aveley, which rhymes with gravely, has no love of strangers.",
    "They read every evening. The FBI knew. The window was open, unhappily.",
    "The two Morlocks wept, and one Morlock sang: “Sooo sad!”",
)


def answer(**notes: dict[str, Any]) -> dict[str, Any]:
    return {"words": [{"number": 0, "word": word, **note} for word, note in notes.items()]}


def listed(*answers: Any, places: Any = None) -> tuple[WordList, ScriptedModel]:
    model = ScriptedModel(
        {WordNotes: answers or [{"words": []}], PlaceNotes: [places or {"places": []}]}
    )
    return list_words(book_of(*STORY), model), model


def test_ordinary_words_are_not_on_the_list() -> None:
    words = list_words(book_of(*STORY), None)
    assert [w.written for w in words.words] == [
        "Aveley", "Kvasir", "Morlock", "Siobhán", "Shh", "Sooo",
    ]  # fmt: skip


def test_every_entry_says_where_it_is_and_what_it_is() -> None:
    book = book_of(*STORY)
    words = list_words(book, None)
    morlock = words.get("Morlock")
    assert morlock is not None
    assert (morlock.count, morlock.kind, morlock.chapters) == (2, WordKind.NAME, (3,))
    assert morlock.first is not None
    place = morlock.first
    assert book.chapters[place.chapter].slice(place.start, place.end) == "Morlocks"
    noise = words.get("Shh")
    assert noise is not None
    assert (noise.kind, noise.said.value) == (WordKind.NOISE, "ʃʌʃ")


def test_without_a_model_a_regular_name_is_left_to_the_voice_and_an_odd_one_is_not() -> None:
    words = list_words(book_of(*STORY), None)
    basis = {w.written: w.said.basis for w in words.words}
    assert basis["Morlock"] is Basis.DEFAULT
    assert basis["Kvasir"] is Basis.INFERRED
    assert basis["Sooo"] is Basis.INFERRED


def test_what_the_book_says_beats_everybody_and_carries_the_quotation() -> None:
    words, _ = listed(answer(Aveley={"ipa": "əˈviːli", "respelling": "uh-VEE-lee"}))
    aveley = words.get("Aveley")
    assert aveley is not None
    assert aveley.said.basis is Basis.DOCUMENTED
    assert aveley.said.value.endswith("eɪvli")
    assert "rhymes with gravely" in aveley.said.evidence[0].quote


def test_a_glossary_in_the_book_counts_as_well() -> None:
    book = book_of("Drem (DRAY-em) is a town. Drem lies far away.")
    drem = list_words(book, None).get("Drem")
    assert drem is not None
    assert (drem.said.value, drem.said.basis) == ("ˈdreɪɛm", Basis.DOCUMENTED)


def test_the_model_learns_who_somebody_is_and_answers_with_labels_only() -> None:
    cast = Cast(characters=(Character(id="s", name="Siobhán Kvasir", summary="An Irish nurse."),))
    model = ScriptedModel(
        {
            WordNotes: [
                answer(
                    Siobhán={
                        "ipa": "ʃɪˈvɔːn", "respelling": "shih-VAWN", "origin": "Irish",
                        "sure": "sure", "reason": "the name",
                    }
                )
            ]
        }
    )  # fmt: skip
    words = list_words(book_of(*STORY), model, cast=cast)
    entry = words.get("Siobhán")
    assert entry is not None
    assert (entry.said.value, entry.origin, entry.respelling) == ("ʃɪˈvɔːn", "Irish", "shih-VAWN")
    assert entry.said.basis is Basis.INFERRED
    assert "An Irish nurse" in model.prompts(WordNotes)[0]


def test_two_spellings_that_disagree_are_doubted() -> None:
    words, _ = listed(answer(Kvasir={"ipa": "kvɑːsɪr", "respelling": "kvuh-ZHAY", "sure": "sure"}))
    entry = words.get("Kvasir")
    assert entry is not None
    assert entry.said.confidence < 0.5
    assert "did not agree" in entry.said.reason


def test_a_hush_without_a_vowel_is_left_to_the_rules() -> None:
    words, _ = listed(answer(Shh={"ipa": "ʃ", "respelling": "sh", "sure": "sure"}))
    hush = words.get("Shh")
    assert hush is not None
    assert hush.said.value == "ʃʌʃ"


def test_nonsense_and_words_nobody_asked_about_change_nothing() -> None:
    by_rule = list_words(book_of(*STORY), None)
    words, _ = listed(answer(Kvasir={"ipa": "42!", "respelling": "?"}, window={"ipa": "ʃ"}))
    assert words.get("Kvasir") == by_rule.get("Kvasir")
    assert words.get("window") is None
    broken, _ = listed(unusable)
    assert broken.get("Kvasir") == by_rule.get("Kvasir")


def test_only_open_places_are_asked_and_the_model_picks_a_reading() -> None:
    choice = {"places": [{"number": 1, "choice": "b", "why": "past"}]}
    words, model = listed(places=choice)
    assert len(model.prompts(PlaceNotes)) == 1
    assert "**read**" in model.prompts(PlaceNotes)[0]
    (reading,) = words.readings
    assert (reading.written, reading.said.value) == ("read", "rɛd")


def test_other_languages_have_no_list_yet() -> None:
    book = book_of(*STORY)
    german = book.model_copy(
        update={"metadata": book.metadata.model_copy(update={"language": "de"})}
    )
    assert list_words(german, SilentModel()) == WordList()
