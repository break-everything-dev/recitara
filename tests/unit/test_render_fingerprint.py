"""When a recorded chapter is out of date, and when it is not."""

import pytest

from recitara.domain.book import Chapter, Paragraph, SourceRef
from recitara.domain.cast import Cast, SeriesWord
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.pronunciation import ChosenReading, UnusualWord, WordKind, WordList
from recitara.domain.script import ChapterScript, Segment, SegmentKind
from recitara.project import stages
from recitara.project.lexicon import for_the_next_book, lexicon_for, sounds_from_user
from recitara.project.manifest import Manifest
from recitara.project.stages import render_fingerprint

TEXT = "Mr. O’Neil met Virginia Otis on Friday."
SCRIPT = ChapterScript(
    chapter=0,
    segments=(Segment(id="s", start=0, end=len(TEXT), paragraph=0, kind=SegmentKind.NARRATION),),
)
CHAPTER = Chapter(
    index=0,
    title="One",
    text=TEXT,
    paragraphs=(
        Paragraph(index=0, start=0, end=len(TEXT), source=SourceRef(file="book.txt", line=1)),
    ),
)


def fingerprint(manifest: Manifest, **pronunciations: str) -> str:
    changed = manifest.model_copy(update={"pronunciations": pronunciations})
    return render_fingerprint(CHAPTER, SCRIPT, Cast(), changed)


@pytest.fixture
def manifest() -> Manifest:
    return Manifest.model_validate({"id": "a-book", "title": "A Book", "engine_in_use": "espeak"})


@pytest.mark.parametrize(
    ("written", "outdated"),
    [
        ("Otis", True),
        ("virginia", True),
        ("O'Neil", True),
        ("Ida", False),
        ("Fri", False),
        ("Canterville", False),
    ],
)
def test_a_pronunciation_only_outdates_chapters_that_contain_the_word(
    manifest: Manifest, written: str, outdated: bool
) -> None:
    changed = fingerprint(manifest, **{written: "oh-tis"})
    assert (changed != fingerprint(manifest)) is outdated


def test_a_changed_respelling_of_a_word_that_occurs_counts(manifest: Manifest) -> None:
    assert fingerprint(manifest, Otis="Oh-tis") != fingerprint(manifest, Otis="Ott-is")


def test_an_update_that_changes_the_sound_outdates_everything(
    manifest: Manifest, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = fingerprint(manifest)
    monkeypatch.setattr(stages, "SOUND_VERSION", "next")
    assert fingerprint(manifest) != before


def words(*entries: UnusualWord, readings: tuple[ChosenReading, ...] = ()) -> WordList:
    return WordList(words=entries, readings=readings)


def entry(written: str, ipa: str, basis: Basis = Basis.INFERRED, chapter: int = 0) -> UnusualWord:
    said = Attributed(value=ipa, basis=basis)
    return UnusualWord(written=written, said=said, chapters=(chapter,))


def test_only_sounds_that_the_voice_is_told_in_this_chapter_count(manifest: Manifest) -> None:
    def print_with(listed: WordList | None) -> str:
        return render_fingerprint(CHAPTER, SCRIPT, Cast(), manifest, listed)

    without = print_with(None)
    assert print_with(words()) == without
    assert print_with(words(entry("Otis", "ˈoʊtɪs", Basis.DEFAULT))) == without
    assert print_with(words(entry("Kvasir", "ˈkvɑːsɪər", chapter=4))) == without
    once = print_with(words(entry("Otis", "ˈoʊtɪs")))
    assert once != without
    assert print_with(words(entry("Otis", "ˈɒtɪs"))) != once


def test_the_user_knows_better_than_the_series_and_the_series_better_than_the_list(
    manifest: Manifest,
) -> None:
    listed = words(entry("Otis", "ˈoʊtɪs"), entry("Virginia", "vərˈdʒɪniə"))
    series = Cast(words=(SeriesWord(written="Otis", said=Attributed(value="ˈɒtɪs")),))
    assert lexicon_for(manifest, series, listed).sounds == {
        "Otis": "ˈɒtɪs",
        "Virginia": "vərˈdʒɪniə",
    }
    chosen = manifest.model_copy(update={"pronunciations": {"Otis": "OO-tis", "Virginia": "Jinny"}})
    lexicon = lexicon_for(chosen, series, listed)
    assert lexicon.sounds == {"Otis": "ˈuːtɪs"}
    assert lexicon.entries == {"Virginia": "Jinny"}


@pytest.mark.parametrize(
    ("typed", "ipa"),
    [("/ʃɪˈvɔːn/", "ʃɪˈvɔːn"), ("shi-VAWN", "ʃɪˈvɔːn"), ("Shivawn", ""), ("/n0t th1s/", "")],
)
def test_a_user_may_type_signs_or_syllables_or_a_spelling(typed: str, ipa: str) -> None:
    assert sounds_from_user(typed) == ipa


def test_the_next_book_gets_the_names_and_what_the_user_decided(manifest: Manifest) -> None:
    chosen = manifest.model_copy(update={"pronunciations": {"munnot": "MUN-ut", "Ida": "Eyeda"}})
    listed = words(
        entry("Otis", "ˈoʊtɪs").model_copy(update={"kind": WordKind.NAME}),
        entry("Friday", "ˈfraɪdeɪ", Basis.DEFAULT).model_copy(update={"kind": WordKind.NAME}),
        entry("nowt", "naʊt"),
    )
    kept = for_the_next_book(chosen, Cast(), listed)
    assert {word.written: word.said.basis for word in kept} == {
        "Otis": Basis.INFERRED,
        "munnot": Basis.USER,
    }
