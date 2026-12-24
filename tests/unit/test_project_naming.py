"""File names from titles."""

from pathlib import Path

import pytest

from recitara.project.naming import (
    common_title,
    first_free,
    is_slug,
    natural_order,
    slugify,
)


@pytest.mark.parametrize(
    ("title", "slug"),
    [
        ("The Canterville Ghost", "the-canterville-ghost"),
        ("L’Été à Orléans", "lete-a-orleans"),
        ("Don't Panic!", "dont-panic"),
        ("Война и мир", "book"),
        ("CON", "book-con"),
        ("  ../../etc/passwd ", "etc-passwd"),
        ("a" * 200, "a" * 60),
        ("", "book"),
    ],
)
def test_titles_become_names_that_work_everywhere(title: str, slug: str) -> None:
    assert slugify(title) == slug
    assert is_slug(slug)


@pytest.mark.parametrize(
    "bad", ["", "..", ".", "a/b", "a\\b", "A", "a..b", "nul", "-a", "a\n", "é"]
)
def test_anything_else_is_not_a_project_id(bad: str) -> None:
    assert not is_slug(bad)


def test_taken_names_get_a_number() -> None:
    assert first_free("emma", {"emma", "emma-2"}.__contains__) == "emma-3"


def test_chapters_sort_as_people_count() -> None:
    names = [Path(n) for n in ("ch10.txt", "ch2.txt", "Ch1.txt", "intro.txt")]
    assert [p.name for p in sorted(names, key=natural_order)] == [
        "Ch1.txt",
        "ch2.txt",
        "ch10.txt",
        "intro.txt",
    ]


def test_chapter_files_reveal_their_common_title() -> None:
    assert common_title(["emma_vol_1.txt", "emma_vol_2.txt"]) == "emma vol"
    assert common_title(["one.txt", "two.txt"]) == ""
