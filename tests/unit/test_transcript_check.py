"""Slips of the recogniser are forgiven, slips of the voice are not.

The transcripts are what Whisper really wrote for clips of The Canterville Ghost.
"""

import pytest

from recitara.domain.report import Verdict, WordIssueKind
from recitara.validation.transcript import check_transcript

SENTENCE = "The old housekeeper tottered off to her own room, wringing her hands in despair."


def verdict(expected: str, heard: str) -> Verdict:
    return check_transcript(expected, heard, min_match=0.9).verdict


@pytest.mark.parametrize(
    ("page", "heard"),
    [
        (  # Names it cannot know, also across word boundaries
            "It is the blood of Lady Eleanore de Canterville, who was murdered on that very spot "
            "by her own husband, Sir Simon de Canterville, in 1575.",
            "It is the blood of Lady Elaine or Dick Canderville, who was murdered on that very "
            "spot by her own husband, Sir Simon Dick Canderville, in 1575.",
        ),
        (
            "Mrs. Otis, who, as Miss Lucretia R. Tappan, of West 53d Street, had been a "
            "celebrated New York belle",
            "Mrs. Otis, who, as Miss Lucretia Artapan of West 53rd Street, had been a celebrated "
            "New York bell.",
        ),
        (  # Numbers and money written its own way
            "he had cheated Charles James Fox out of £50,000 at Crockford's",
            "He had cheated Charles James Fox out of 50,000 pounds at Cockfords.",
        ),
        (  # Words that sound the same
            "Have you no place where you can sleep, whom Mrs. Otis would not know?",
            "Have you know place where you can sleep, who Mrs. Otis would not no?",
        ),
        (  # Words joined and split
            "for ever half way down-stairs some one saw to-day's grey colour",
            "Forever halfway downstairs someone saw today's gray color.",
        ),
        (  # Homophones and near misses
            "I have always been of opinion that emigration is the only thing for England.",
            "I have always been of opinion that immigration is the only thing for England.",
        ),
        (  # One small word lost in a long sentence
            "with the knave of diamonds half-way down his throat, and confessed",
            "with a nave of diamonds halfway down his throat and confessed",
        ),
    ],
)
def test_harmless_slips_pass(page: str, heard: str) -> None:
    assert verdict(page, heard) is Verdict.PASS


@pytest.mark.parametrize(
    "heard",
    [
        "The old housekeeper off to her own room, wringing her hands in despair.",
        "The old housekeeper tottered off wringing her hands in despair.",
        "The old housekeeper tottered off to her own room, wringing her hands in",
        "The old housekeeper tottered off to her own room.",
        "The old housekeeper tottered off to her own room to her own room, wringing her hands in "
        "despair.",
        f"{SENTENCE} {SENTENCE}",
        f"{SENTENCE} Thank you for watching.",
        "The old housekeeper tottered off to her own room, clapping her hands in despair.",
        "The old housekeeper tottered awfully two hero groom, wringing her hands in despair.",
        "Death must be so beautiful.",
        "",
    ],
)
def test_faults_fail(heard: str) -> None:
    assert verdict(SENTENCE, heard) is Verdict.FAIL


@pytest.mark.parametrize(
    ("page", "heard", "expected"),
    [
        ("“Oh!”", "Oh.", Verdict.PASS),
        ("“Oh!”", "Ugh.", Verdict.WARN),
        ("“Oh!”", "", Verdict.WARN),
        ("“I will.”", "I wish.", Verdict.WARN),
        ("“Papa!”", "Papar!", Verdict.PASS),
        ("“Sir!”", "Sir, sir, sir.", Verdict.FAIL),
        ("she said,", "He said.", Verdict.FAIL),
        ("“Never!”", "I should say that this is never enough", Verdict.FAIL),
    ],
)
def test_exclamations_are_judged_leniently(page: str, heard: str, expected: Verdict) -> None:
    assert verdict(page, heard) is expected


@pytest.mark.parametrize("start", ["What", "Wh-wh-what", "Woah, woah, what"])
def test_stammering_is_not_held_against_the_page(start: str) -> None:
    assert verdict("W-w-what is this thing?", f"{start} is this thing?") is Verdict.PASS


def test_an_unknown_word_heard_as_several_is_no_reason_for_a_remark() -> None:
    check = check_transcript("went the quizzerdrome.", "went the quiz or drum", min_match=0.9)
    assert (check.verdict, check.match, check.issues) == (Verdict.PASS, 1.0, ())


def test_a_doubtful_word_is_pointed_out_without_failing_the_line() -> None:
    page = "As she was running past the chamber she fancied she saw some one inside."
    heard = "As she was running past the chamber, she founds she saw someone inside."
    assert verdict(page, heard) is Verdict.WARN


def test_a_recogniser_that_doubts_itself_raises_no_alarm() -> None:
    def judged(page: str, heard: str, **confidence: float) -> Verdict:
        return check_transcript(page, heard, min_match=0.9, confidence=confidence).verdict

    assert judged("asked Nell.", "Asked now.", now=0.11) is Verdict.PASS
    assert judged("she panted.", "He panted.", he=0.74) is Verdict.FAIL
    assert judged("“Grandfather,”", "That's it.", thats=0.2, it=0.2) is Verdict.WARN
    assert judged("She was married again.", "She was married.", married=0.1) is Verdict.FAIL


@pytest.mark.parametrize(
    ("page", "heard"),
    [("a great ewer of water", "a great yewer of water"), ("this error", "this era")],
)
def test_words_that_only_differ_in_spelling_pass(page: str, heard: str) -> None:
    assert verdict(page, heard) is Verdict.PASS


def test_too_many_slips_in_one_line_are_a_warning_at_least() -> None:
    page = "Gardenias and the peerage were his only weaknesses."
    assert verdict(page, "Thadine os and the period were his only weaknesses.") is Verdict.WARN


def test_issues_say_where_and_what() -> None:
    check = check_transcript(
        "She was running past the Tapestry Chamber.",
        "She was walking past the Chamber now.",
        min_match=0.9,
    )
    assert [(i.kind, i.expected, i.heard, i.word_index) for i in check.issues] == [
        (WordIssueKind.DIFFERENT, "running", "walking", 2),
        (WordIssueKind.MISSING, "tapestry", "", 5),
        (WordIssueKind.EXTRA, "", "now", 7),
    ]
    assert check.match == pytest.approx(5 / 7, abs=0.001)


def test_a_line_without_words_has_nothing_to_get_wrong() -> None:
    assert verdict("—", "") is Verdict.PASS


def test_a_long_passage_is_compared_quickly() -> None:
    page = " ".join(f"{SENTENCE} In {year} the ghost returned." for year in range(1600, 1620))
    assert verdict(page, page.lower()) is Verdict.PASS
