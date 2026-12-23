"""Names and unusual words: listed, heard, changed; over HTTP, by the client and by command."""

import json
from pathlib import Path

import pytest
from served import Served
from studio_fakes import ToneEngine
from typer.testing import CliRunner

from recitara.analysis.words import list_words
from recitara.cli.main import app
from recitara.cli.session import Session
from recitara.contract.errors import InvalidChangeError, NotFoundError
from recitara.contract.words import WordInfo
from recitara.domain.book import Book, BookMetadata, Chapter, Paragraph, SourceRef, Span
from recitara.domain.cast import SeriesWord
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.pronunciation import WordList
from recitara.project.lexicon import lexicon_for
from recitara.project.studio import Studio
from recitara.project.words import sentence_at

BOOK = """The Door

"Who is there?" said Alice.

Siobhán came in. "I am looking for Zorblax," she told them.

"Zorblax went to the garden," said Tom.

CHAPTER The Window

"Look, Zorblax!" said Alice. The nurse from Przemyśl shook her head.

"The wind," said Tom.
"""


@pytest.fixture
def file(tmp_path: Path) -> Path:
    path = tmp_path / "strange.txt"
    path.write_text(BOOK, encoding="utf-8")
    return path


@pytest.fixture
def engine() -> ToneEngine:
    return ToneEngine()


@pytest.fixture
def studio(make_studio, engine: ToneEngine) -> Studio:
    return make_studio(engine, list_words=list_words)


@pytest.fixture
def project(studio: Studio, file: Path) -> str:
    project_id = studio.intake.from_paths([file]).id
    studio.reading.analyse(project_id)
    return project_id


@pytest.fixture
def served(make_service, engine: ToneEngine) -> Served:
    return make_service(engine, list_words=list_words)


def listed_as_left_to_the_voice(book, model, **options) -> WordList:
    """The list, as if nobody had an idea about any word."""
    found = list_words(book, model, **options)
    left = [
        word.model_copy(update={"said": word.said.model_copy(update={"basis": Basis.DEFAULT})})
        for word in found.words
    ]
    return found.model_copy(update={"words": tuple(left)})


def written(words: list[WordInfo]) -> list[str]:
    return [word.written for word in words]


def test_what_most_deserves_an_ear_comes_first(studio: Studio, project: str) -> None:
    listed = studio.words.all(project)
    assert written(listed)[0] == "Zorblax"
    assert set(written(listed)) >= {"Siobhán", "Przemyśl"}
    first = listed[0]
    assert (first.count, first.sure) == (3, False)
    assert first.said
    assert first.ipa
    assert first.sentence == '"I am looking for Zorblax," she told them.'
    assert first.reason
    assert not {"garden", "Alice", "Tom", "nurse"} & set(written(listed))


def test_a_sentence_does_not_end_after_a_title_and_a_long_one_is_cut_between_clauses() -> None:
    text = (
        "He went home. When Mr. Otis, the American Minister, bought the house, every one told him "
        "he was doing a very foolish thing, as there was no doubt at all that the place was "
        "haunted; indeed Lord Canterville himself, who was a man of honour, had felt it his duty "
        "to mention the fact when they came to discuss terms."
    )
    chapter = Chapter(
        index=0,
        title="I",
        text=text,
        paragraphs=(
            Paragraph(index=0, start=0, end=len(text), source=SourceRef(file="x", line=1)),
        ),
    )
    book = Book(metadata=BookMetadata(title="x"), chapters=(chapter,))
    at = text.index("Otis")
    found = sentence_at(book, Span(chapter=0, start=at, end=at + 4))
    assert found.startswith("When Mr. Otis")
    assert found.endswith((",", ";"))


def test_a_book_from_before_there_was_a_list_gets_one(studio: Studio, project: str) -> None:
    (studio.store.open(project).root / "words.json").unlink()
    assert "Zorblax" in written(studio.words.all(project))


def test_people_see_what_the_voice_will_say_and_not_our_guess(studio: Studio, project: str) -> None:
    word = studio.words.get(project, "Zorblax")
    assert word.basis is Basis.DEFAULT
    assert (word.by_voice, word.ipa, word.sure) == (True, "ˈzoʊrblæʃ", False)


def test_a_voice_that_would_name_letters_is_told_a_guess(
    make_studio, engine: ToneEngine, tmp_path: Path
) -> None:
    studio = make_studio(engine, list_words=listed_as_left_to_the_voice)
    file = tmp_path / "left.txt"
    file.write_text(BOOK.replace("Przemyśl", "Mbwetu"), encoding="utf-8")
    project = studio.intake.from_paths([file]).id
    studio.reading.analyse(project)
    studio.production.render(project)
    folder = studio.store.open(project)
    told = lexicon_for(folder.manifest(), folder.cast(), folder.words()).sounds
    assert "Mbwetu" in told
    assert "Zorblax" not in told, "that one it can say"
    word = studio.words.get(project, "Mbwetu")
    assert (word.basis, word.by_voice, word.sure) == (Basis.INFERRED, False, False)
    assert "name its letters" in word.reason
    assert not studio.details.get(project).stages.rendered.pending


def test_a_list_from_an_older_version_is_made_again(studio: Studio, project: str) -> None:
    folder = studio.store.open(project)
    words = folder.words()
    assert words is not None
    old = words.model_copy(update={"schema_version": 1, "words": ()})
    with folder.changing():
        folder.save_words(old)
    assert "Zorblax" in written(studio.words.all(project))


def test_a_decision_is_kept_and_outdates_only_the_chapters_with_the_word(
    studio: Studio, project: str
) -> None:
    studio.production.render(project)
    changed = studio.words.decide(project, "Przemyśl", "PSHEH-mishl")
    assert changed is not None
    assert (changed.said, changed.basis, changed.sure) == ("PSHEH-mishl", Basis.USER, True)
    assert written(studio.words.all(project))[-1] == "Przemyśl", "decided: nothing left to do"
    assert studio.details.get(project).stages.rendered.pending == (1,)

    forgotten = studio.words.decide(project, "Przemyśl", "")
    assert forgotten is not None
    assert forgotten.basis is not Basis.USER
    assert studio.details.get(project).stages.rendered.pending == ()


def test_a_cast_with_damaged_sounds_does_not_stop_the_book(studio: Studio, project: str) -> None:
    before, folder = studio.words.all(project), studio.store.open(project)
    told = lexicon_for(folder.manifest(), None, folder.words()).sounds
    assert "Przemyśl" in told
    word = SeriesWord(written="Przemyśl", said=Attributed(value="zɔ?[[blax", basis=Basis.USER))
    cast = studio.casts.get(project).model_copy(update={"words": (word,)})
    folder.save_cast(cast)
    assert studio.words.all(project) == before
    assert lexicon_for(folder.manifest(), cast, folder.words()).sounds == told


def test_any_word_of_the_book_can_be_put_on_the_list(studio: Studio, project: str) -> None:
    added = studio.words.decide(project, "garden", "/ˈɡɑːdɪn/")
    assert added is not None
    assert (added.count, added.ipa) == (1, "ˈɡɑːdɪn")
    assert studio.words.decide(project, "garden", "") is None
    with pytest.raises(InvalidChangeError, match="does not occur"):
        studio.words.decide(project, "castle", "KAH-sul")
    with pytest.raises(InvalidChangeError, match="her-MY-uh-nee"):
        studio.words.decide(project, "garden", "/g4rd3n/")


def test_a_word_is_heard_in_its_sentence_alone_or_another_way(
    studio: Studio, project: str, engine: ToneEngine
) -> None:
    engine.said.clear()
    assert studio.listening.word(project, "Siobhán").text == "Siobhán came in."
    assert studio.listening.word(project, "Siobhán", in_sentence=False).text == "Siobhán"
    studio.listening.word(project, "Siobhán", said="shivonn")
    assert engine.said[-1].text.startswith("shivonn")
    assert studio.words.get(project, "Siobhán").basis is not Basis.USER, "tried, not kept"
    with pytest.raises(NotFoundError, match="castle"):
        studio.listening.word(project, "castle")


def test_the_same_through_the_service(served: Served, file: Path) -> None:
    client = served.client
    project = client.create_project([file]).project.id
    client.finish(client.analyse(project).id)
    assert client.words(project)[0].written == "Zorblax"
    heard = client.hear_word(project, "Przemyśl", said="PSHEH-mishl")
    assert heard.text == "The nurse from Przemyśl shook her head."
    assert heard.wav[:4] == b"RIFF"
    last = client.change_word(project, "Zorblax", "ZOR-blaks")[-1]
    assert (last.written, last.said) == ("Zorblax", "ZOR-blaks")
    assert client.pronunciations(project) == {"Zorblax": "ZOR-blaks"}
    assert client.change_word(project, "Zorblax", "")[0].written == "Zorblax"


def test_the_same_from_the_command_line(
    make_studio, project: str, engine: ToneEngine, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("COLUMNS", "160")

    def run(*args: str) -> str:
        session = Session(lambda: make_studio(engine, list_words=list_words))
        result = CliRunner().invoke(app, ["words", project, *args], obj=session)
        assert result.exit_code == 0, result.output
        return result.stdout

    assert run().splitlines()[1].startswith("Zorblax")
    assert "render" in run("--set", "Zorblax=ZOR-blaks", "--set", "Siobhán=shih-VAWN")
    entries = {word["written"]: word for word in json.loads(run("--json"))}
    assert entries["Siobhán"]["said"] == "shih-VAWN"
    run("--forget", "Siobhán")
    assert "yours" not in next(line for line in run().splitlines() if "Siobhán" in line)
    sound = tmp_path / "z.wav"
    run("--hear", "Zorblax", "--as", "zorr-blax", "--alone", "--out", str(sound))
    assert sound.read_bytes()[:4] == b"RIFF"
    wrong = CliRunner().invoke(app, ["words", project, "--set", "Zorblax"])
    assert wrong.exit_code == 2
