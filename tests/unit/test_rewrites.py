"""A second opinion on the spoken form: no rule may vouch for itself."""

import pytest

from recitara.domain.report import Rewrite, Verdict
from recitara.domain.settings import ValidationSettings
from recitara.speechtext import to_spoken
from recitara.validation import check_clip
from recitara.validation.rewrites import doubtful_rewrites


@pytest.mark.parametrize(
    ("page", "spoken", "written"),
    [
        ("A decent chap. I liked him.", "A decent chapter I liked him.", "chap"),
        ("exclude me from P. I shall never", "exclude me from Page one shall never", "I"),
        ("room for 5 in the hall", "room for five inches the hall", "in"),
        ("I gave her the art. The rest", "I gave her the article The rest", "art"),
        ("He said no. We left.", "He said number We left.", "no"),
        ("the Book I read", "the Book one read", "I"),
        ("I will not marry him", "I will marry him", "not"),
    ],
)
def test_words_replaced_without_a_reason_are_reported(page: str, spoken: str, written: str) -> None:
    (rewrite,) = doubtful_rewrites(page, spoken)
    assert written in rewrite.written.split()


@pytest.mark.parametrize(
    "page",
    [
        "Mr. and Mrs. Otis paid £5 10s. 6d. at No. 5, St. James's, on Dec. 3, 1865, at 3.30 p.m.",
        "CHAPTER IV.—Louis XIV, Charles I. had, and Book II, vol. iii., pp. 4-5, §3, 45° F.",
        "Col. Mustard & Co., E. F. Benson, Esq., of the U.S.A., i.e. Mr. B—— of the ——shire",
        "He walked 2½ miles, etc., in the '90s; the 53d Street, 12 May, 7 1/2d. a lb.",
        "“Don’t,” said he, “I’ll—oh, _never_ mind… it’s Cæsar’s début.”",
    ],
)
def test_real_abbreviations_and_numbers_are_not(page: str) -> None:
    assert doubtful_rewrites(page, to_spoken(page)) == ()


def test_the_report_of_a_clip_names_them(monkeypatch: pytest.MonkeyPatch) -> None:
    from test_clip_check import Hears, clip

    page = "He was a decent chap. I liked him very much."
    wrong = page.replace("chap.", "chapter")
    monkeypatch.setattr("recitara.validation.to_spoken", lambda text, **_: wrong)
    report = check_clip(
        clip(),
        utterance_id="u1",
        segment_ids=("c1-p1-s1",),
        speaker="narrator",
        expected=page,
        recogniser=Hears(wrong),
        settings=ValidationSettings(),
    )
    assert report.verdict is Verdict.WARN
    assert report.rewrites == (Rewrite(written="chap", spoken="chapter"),)
