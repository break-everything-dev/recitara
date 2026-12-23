"""Names are checked by their sound: another spelling is fine, named letters are not."""

import pytest
from test_clip_check import Hears, clip

from recitara.domain.report import ClipReport, Verdict
from recitara.domain.settings import ValidationSettings
from recitara.ports import SaidAs
from recitara.validation import check_clip
from recitara.validation.by_ear import heard_as

LINE = "Old {} put down the tray and looked at the three of them."


def check(word: str, ipa: str, heard: str) -> ClipReport:
    line = LINE.format(word)
    return check_clip(
        clip(),
        utterance_id="u1",
        segment_ids=("s",),
        speaker="narrator",
        expected=line,
        recogniser=Hears(LINE.format(heard)),
        settings=ValidationSettings(),
        line=line,
        sounds=(SaidAs(4, 4 + len(word), ipa),),
    )


@pytest.mark.parametrize(
    ("word", "ipa", "heard"),
    [
        ("Siobhán", "ʃɪˈvɔːn", "Shivawn"),
        ("Siobhán", "ʃɪˈvɔːn", "she vaughn"),
        ("Hermione", "hərˈmaɪəni", "her my honey"),
        ("Aoife", "ˈiːfə", "IFA"),
        ("Oaxaca", "wəˈhɑːkə", "Wahaka"),
        ("Oaxaca", "wəˈhɑːkə", "Oaxaca"),
        ("Pfft", "pəft", "puffed"),
        ("Kvasir", "ˈkvɑːsɪər", "Kvaseer"),
        ("Sycorax", "ˈsɪkəræks", "Sickorax"),
    ],
)
def test_a_name_said_as_intended_passes_however_it_is_written_down(
    word: str, ipa: str, heard: str
) -> None:
    report = check(word, ipa, heard)
    assert report.verdict is Verdict.PASS
    assert report.words[0].heard == heard
    assert report.transcript.heard == LINE.format(heard)


@pytest.mark.parametrize(
    ("word", "ipa", "heard"),
    [
        ("Shh", "ʃʃʃ", "SHH"),
        ("Shh", "ʃʃʃ", "S.H.H."),
        ("Kvasir", "ˈkvɑːsɪər", "K. Vasir"),
        ("Zbigniew", "ˈzbɪɡnjɛf", "Z-Big New"),
        ("Pfft", "pəft", "PFFT"),
    ],
)
def test_a_word_that_was_spelt_out_fails(word: str, ipa: str, heard: str) -> None:
    report = check(word, ipa, heard)
    assert report.verdict is Verdict.FAIL
    assert report.words[0].verdict is Verdict.FAIL


def test_a_garbled_name_fails_and_says_what_was_meant() -> None:
    report = check("Cholmondeley", "ˈtʃʌmli", "the Mandalay road")
    (word,) = report.words
    assert (word.verdict, word.respelling) == (Verdict.FAIL, "CHUM-lee")


def test_letters_that_are_meant_as_letters_are_no_fault() -> None:
    report = check("BBC", "ˌbiːbiːˈsiː", "BBC")
    assert report.verdict is Verdict.PASS


def test_a_neighbour_that_ran_into_the_name_is_weighed_with_it() -> None:
    line = "She turned round, and Siobhán was gone."
    start = line.index("Siobhán")
    heard = heard_as(line, start, start + 7, "ʃɪˈvɔːn", "She turned round, and she won't was gone.")
    assert heard.text == "she won't"
    joined = heard_as(line, start, start + 7, "ʃɪˈvɔːn", "She turned round, Anshivawn was gone.")
    assert (joined.written, joined.text) == ("and Siobhán", "Anshivawn")
    assert joined.share < 0.3


def test_other_words_are_compared_with_the_page_as_before() -> None:
    line = LINE.format("Siobhán")
    report = check_clip(
        clip(),
        utterance_id="u1",
        segment_ids=("s",),
        speaker="narrator",
        expected=line,
        recogniser=Hears("Old Shivawn put down the tray."),
        settings=ValidationSettings(),
        line=line,
        sounds=(SaidAs(4, 11, "ʃɪˈvɔːn"),),
    )
    assert report.words[0].verdict is Verdict.PASS
    assert report.transcript.verdict is Verdict.FAIL
