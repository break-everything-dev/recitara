"""The Canterville Ghost, as read by the rules and by a strong model.

``canterville.txt`` is the public-domain text of Project Gutenberg's edition 14522.
``canterville-answers.json`` holds the real answers of a large model to all sixteen prompts
of the first production, given through the relay provider. Speakers are checked against labels
made by hand.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from analysis_books import book_of
from analysis_models import ScriptedModel, SilentModel

from recitara.analysis import Analysis, analyse_book
from recitara.analysis.answers import LineNotes, PeopleNotes, SceneNotes, VoiceNotes
from recitara.domain.book import Book
from recitara.domain.cast import CharacterRole
from recitara.domain.evidence import Basis, Evidence

DATA = Path(__file__).parent / "data"

# One letter per spoken segment, chapter by chapter.
SPEAKERS = (
    "CCOOCCOCCUMUUMMUWWWOOMMOOUU",
    "WWOO",
    "OOOOMMGG",
    "T",
    "VVGGVGGVGVGVVGGVGVGGVGGVGGVVGGVGGVVVVGGVVHHAGG",
    "DDODOOTMVVTTVD",
    "OOCODVDDVDVDVD",
)
NAMES = {
    "C": "Lord Canterville",
    "O": "Mr. Otis",
    "M": "Mrs. Otis",
    "U": "Mrs. Umney",
    "W": "Washington",
    "V": "Virginia",
    "G": "the ghost",
    "T": "the twins",
    "D": "the little Duke",
    "H": "little huntsmen",
    "A": "horrible animals",
}


@pytest.fixture(scope="module")
def book() -> Book:
    text = (DATA / "canterville.txt").read_text(encoding="utf-8")
    return book_of(*text.split("\n\n\n\n"))


@pytest.fixture(scope="module")
def answers() -> dict[type[Any], list[Any]]:
    forms = {"people": PeopleNotes, "voices": VoiceNotes, "lines": LineNotes, "scenes": SceneNotes}
    found: dict[type[Any], list[Any]] = {form: [] for form in forms.values()}
    for row in json.loads((DATA / "canterville-answers.json").read_text(encoding="utf-8")):
        found[forms[row["prompt"]]].append(row["answer"])
    return found


@pytest.fixture(scope="module")
def by_model(book: Book, answers: dict[type[Any], list[Any]]) -> Analysis:
    return analyse_book(book, ScriptedModel(answers))


def misses(book: Book, analysis: Analysis) -> list[str]:
    """Spoken segments with another speaker than the label says."""
    names = {c.id: {n.lower() for n in (c.name, *c.aliases)} for c in analysis.cast.characters}
    wrong: list[str] = []
    for script in analysis.scripts:
        text = book.chapters[script.chapter].text
        spoken = [s for s in script.segments if text[s.start] == '"']
        for letter, segment in zip(SPEAKERS[script.chapter], spoken, strict=True):
            if NAMES[letter].lower() not in names.get(segment.speaker, set()):
                wrong.append(
                    f"{letter}, not {segment.speaker}: {text[segment.start : segment.end]}"
                )
    return wrong


def test_the_rules_find_nearly_every_speaker(book: Book) -> None:
    analysis = analyse_book(book, None)
    assert sum(map(len, SPEAKERS)) == 114
    assert len(misses(book, analysis)) <= 5
    ages = {c.name: c.design.age for c in analysis.cast.characters}
    assert ages["Miss Virginia E. Otis"].value == 15
    assert ages["Miss Virginia E. Otis"].basis is Basis.DOCUMENTED
    assert ages["Mrs. Umney"].value == 70


def test_the_model_finds_every_speaker(book: Book, by_model: Analysis) -> None:
    # Words that Mr. Otis once wrote and nobody says here are left to the narrator.
    (written,) = misses(book, by_model)
    assert written.startswith('O, not narrator: "was not without apprehension')
    assert by_model.warnings == ()


def test_everything_documented_is_quoted_from_the_book(book: Book, by_model: Analysis) -> None:
    proofs: list[Evidence] = []
    for character in by_model.cast.characters:
        design = character.design
        for known in (
            *(t.detail for t in character.traits),
            design.gender,
            design.age,
            design.pitch,
        ):
            assert known.basis is not Basis.DOCUMENTED or known.evidence
            proofs += known.evidence
    for script in by_model.scripts:
        for cue in script.cues:
            assert cue.evidence
            proofs += cue.evidence
    assert len(proofs) > 60
    for proof in proofs:
        chapter = book.chapters[proof.span.chapter]
        assert chapter.slice(proof.span.start, proof.span.end) == proof.quote


def test_voices_come_out_as_a_casting_director_wants_them(by_model: Analysis) -> None:
    umney = by_model.cast.get("mrs-umney")
    assert umney is not None
    assert umney.design.age.value == 72
    assert umney.design.pitch.basis is Basis.DOCUMENTED
    assert "low" in umney.design.pitch.evidence[0].quote
    twins = by_model.cast.get("the-twins")
    assert twins is not None
    assert twins.role is CharacterRole.GROUP


def test_virginia_grows_up_in_the_last_chapter(by_model: Analysis) -> None:
    virginia = by_model.cast.get("miss-virginia-e-otis")
    assert virginia is not None
    assert [(p.chapter, p.design.age.value) for p in virginia.phases] == [(0, 15), (6, 21)]


def test_thunder_strikes_where_the_text_says_so(book: Book, by_model: Analysis) -> None:
    cue = next(c for c in by_model.scripts[0].cues if "thunder" in c.sound)
    assert book.chapters[0].text[cue.at : cue.until] == "a fearful peal of thunder"


def test_scenes_leave_no_gap(book: Book, by_model: Analysis) -> None:
    for script in by_model.scripts:
        covered = [n for s in script.scenes for n in range(s.first_paragraph, s.last_paragraph + 1)]
        assert covered == list(range(len(book.chapters[script.chapter].paragraphs)))
        assert all(len(scene.ambience) <= 2 for scene in script.scenes)


def test_a_second_run_needs_no_model(
    book: Book, answers: dict[type[Any], list[Any]], by_model: Analysis, tmp_path: Path
) -> None:
    first = analyse_book(book, ScriptedModel(answers), cache_dir=tmp_path)
    again = analyse_book(book, SilentModel(), cache_dir=tmp_path)
    assert first == again == by_model
