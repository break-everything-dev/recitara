"""When a recorded chapter is out of date, and when it is not."""

import pytest

from recitara.domain.book import Chapter, Paragraph, SourceRef
from recitara.domain.cast import Cast
from recitara.domain.script import ChapterScript, Segment, SegmentKind
from recitara.project import stages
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
