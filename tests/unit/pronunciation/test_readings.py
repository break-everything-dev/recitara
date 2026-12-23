"""Words with two readings, decided by what stands next to them."""

import pytest
from pronunciation_set import READINGS

from recitara.pronunciation.readings import occurrences


def test_the_rules_are_silent_or_right_on_the_test_set() -> None:
    decided = 0
    for row in READINGS:
        before, word, after = row["sentence"].split("*")
        found = [o for o in occurrences(before + word + after) if o.start == len(before)]
        chosen = found[0].chosen
        if chosen is not None:
            assert chosen.ipa == row["sounds"], row["sentence"]
            decided += 1
    assert decided >= 22


@pytest.mark.parametrize(
    ("sentence", "ipa"),
    [
        ("He read the letter twice.", "rɛd"),
        ("Did he read the letter?", "riːd"),
        ("They had been read before.", "rɛd"),
        ("It was as heavy as lead.", "lɛd"),
        ("The third of August was a Sunday.", None),
        ("It does not matter.", "dʌz"),
    ],
)
def test_the_neighbours_decide(sentence: str, ipa: str | None) -> None:
    (found,) = occurrences(sentence)
    assert (found.chosen.ipa if found.chosen else None) == ipa


def test_what_neighbours_leave_open_is_reported_as_open() -> None:
    (found,) = occurrences("They read every evening after supper.")
    assert found.is_open
    (month,) = occurrences("August came.")
    assert not month.is_open
