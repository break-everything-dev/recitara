"""Who can be whom, judging by the name alone."""

import pytest

from recitara.analysis.names import (
    clearly_different,
    gender_of_name,
    is_generic,
    is_plural,
    same_name,
    slug,
)
from recitara.domain.voice import Gender


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("Mr. Otis", "Mr. Hiram B. Otis"),
        ("Virginia", "Miss Virginia E. Otis"),
        ("little Virginia", "Virginia"),
        ("the old housekeeper", "the housekeeper"),
        ("The Ghost", "the ghost"),
        ("Dr. Watson", "Doctor Watson"),
    ],
)
def test_names_that_fit_together(one: str, other: str) -> None:
    assert same_name(one, other)
    assert same_name(other, one)
    assert not clearly_different(one, other)


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("Mr. Otis", "Mrs. Otis"),
        ("Mr. Otis", "Miss Otis"),
        ("Mr. Otis", "Washington Otis"),
        ("Virginia", "Washington"),
        ("the old man", "the man"),
        ("the Ghost", "the Duke"),
    ],
)
def test_names_that_do_not(one: str, other: str) -> None:
    assert not same_name(one, other)
    assert not same_name(other, one)


def test_members_of_a_family_are_clearly_different() -> None:
    assert clearly_different("Washington Otis", "Virginia Otis")
    assert clearly_different("Mr. Bennet", "Mrs. Bennet")
    assert not clearly_different("Tom Sawyer", "Thomas Sawyer")
    assert not clearly_different("the Ghost", "Sir Simon de Canterville")


@pytest.mark.parametrize(
    ("name", "gender"),
    [
        ("Mrs. Umney", Gender.FEMALE),
        ("Lord Canterville", Gender.MALE),
        ("the little girl", Gender.FEMALE),
        ("the young Duke", Gender.MALE),
        ("Dr. Watson", None),
        ("the ghost", None),
        ("Washington", None),
    ],
)
def test_gender_from_titles_and_nouns(name: str, gender: Gender | None) -> None:
    assert gender_of_name(name) is gender


def test_descriptions_that_need_context_and_groups() -> None:
    assert is_generic("the old man")
    assert not is_generic("the housekeeper")
    assert is_plural("the twins")
    assert is_plural("the crowd")
    assert not is_plural("the duchess")
    assert not is_plural("James")


def test_ids_are_readable_and_never_reserved() -> None:
    assert slug("Mrs. Umney") == "mrs-umney"
    assert slug("Éponine Thénardier") == "eponine-thenardier"
    assert slug("Mrs. Umney", {"mrs-umney"}) == "mrs-umney-2"
    assert slug("Narrator") == "narrator-2"
    assert slug("Наташа") == "speaker"
