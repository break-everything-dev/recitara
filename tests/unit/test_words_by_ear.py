"""Names are checked by their sound: another spelling is fine, named letters are not."""

import pytest
from test_clip_check import Hears, clip

from recitara.domain.report import ClipReport, Verdict
from recitara.domain.settings import ValidationSettings
from recitara.ports import SaidAs
from recitara.pronunciation.marking import Glossary
from recitara.speechtext import to_spoken
from recitara.validation import check_clip
from recitara.validation.by_ear import check_words, heard_as
from recitara.validation.transcript import check_transcript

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


def judged(page: str, heard: str) -> tuple[list[tuple[str, Verdict]], str]:
    line = to_spoken(page)
    marks = Glossary({"Vgvok": "vəɡˈvɒk"}).in_line(line, page, 0, 0)
    checks, transcript = check_words(line, marks, heard)
    return [(check.word, check.verdict) for check in checks], transcript


@pytest.mark.parametrize(
    ("page", "heard"),
    [
        ("“Vgvok. V, G, V, O, K,”", "Vigvok, VGVOK."),
        ("“Vgvok. V, G, V, O, K,”", "Vigvok. V.G.V.O.K."),
        ("“Vgvok. V, G, V, O, K,”", "Vig Vok, V-G-V-O-K"),
        ("“S-i-o-b-h-á-n,”", "S-I-O-B-H-A-N"),
        ("“S-i-o-b-h-á-n,”", "SIOBHAN."),
        ("“C-A-T spells cat,”", "C.A.T. spells cat."),
        ("“C-A-T spells cat,”", "c-a-t spells cat."),
        ("“Mind your Ps and Qs,”", "Mind your P's and Q's."),
        ("“Mind your Ps and Qs,”", "Mind your peas and cues."),
        ("“C-A-T spells cat,”", "C80 spells cat."),
        ("Three Bs and a C.", "3B's and a C."),
        ("Both have PhDs.", "Both have PHDs."),
        ("The FBI and the U.S.A.", "The F.B.I. and the U.S.A."),
        ("“N-n-no,” he said.", "No, no, no, he said."),
        ("“N-n-no,” he said.", "N-n-no, he said."),
        ("“I w-w-won't.”", "I won't."),
        ("“I w-w-won't.”", "I wuh-wuh-won't."),
    ],
)
def test_letters_and_stammering_are_right_however_they_are_written_down(
    page: str, heard: str
) -> None:
    checks, transcript = judged(page, heard)
    assert all(verdict is Verdict.PASS for _, verdict in checks)
    line = to_spoken(page)
    assert check_transcript(line, transcript, min_match=0.9).verdict is Verdict.PASS


@pytest.mark.parametrize(
    ("page", "heard", "wrong"),
    [
        ("“Mind your Ps and Qs,”", "Mind your sowing kiss.", ["Ps", "Qs"]),
        ("“Mind your Ps and Qs,”", "Mind your PS and QS.", ["Ps", "Qs"]),
        ("“S-i-o-b-h-á-n,”", "Siobhan.", ["S, i, o, b, h, á, n"]),
        ("“C-A-T spells cat,”", "Cat spells cat.", ["C, A, T"]),
        ("Spell it with two Ls and two Os.", "Spell it with 2LS and 2OS.", ["Ls", "Os"]),
        ("“N-n-no,”", "None on ill.", ["N-n-no"]),
        ("She sang in the YMCA choir.", "She sang in the Imca choir.", ["YMCA"]),
    ],
)
def test_letters_that_did_not_come_out_are_noticed(page: str, heard: str, wrong: list[str]) -> None:
    checks, _ = judged(page, heard)
    assert [word for word, verdict in checks if verdict is not Verdict.PASS] == wrong
