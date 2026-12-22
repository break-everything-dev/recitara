"""Did the page's own words reach the voice?

The transcript is compared with the *spoken form* of a line, because the voice was asked for
'Mister' and not for 'Mr.'. So a wrong rule would vouch for itself: 'a decent chap. I' turned
into 'a decent chapter I', the voice said so, and the check agreed. This module looks at the
page and the spoken form without knowing the rules. A replaced word needs a reason here as well:
it is no word at all ('Mr'), it goes with a number ('No. 5'), or with a name ('Col. Mustard').
Whatever has none is reported to the user. It errs on the side of asking.
"""

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from recitara.domain.report import Rewrite

_TOKEN = re.compile(r"[^\W_]+(?:'[^\W_]+)*")
_NEVER_WORDS = frozenset(
    [
        "mr",
        "mrs",
        "ms",
        "dr",
        "st",
        "ste",
        "mt",
        "ft",
        "messrs",
        "capt",
        "lieut",
        "lt",
        "sgt",
        "sergt",
        "supt",
        "mme",
        "mlle",
        "mm",
        "prof",
        "revd",
        "rt",
        "cpl",
        "pte",
        "mss",
        "thos",
        "wm",
        "chas",
        "geo",
        "jas",
        "jno",
        "benj",
        "robt",
        "esq",
        "jr",
        "jun",
        "sr",
        "bros",
        "ltd",
        "etc",
        "viz",
        "vs",
        "cf",
        "ibid",
        "oz",
        "lb",
        "lbs",
        "yd",
        "yds",
        "cwt",
        "hr",
        "hrs",
        "mins",
        "km",
        "cm",
        "kg",
        "mph",
        "vol",
        "vols",
        "bk",
        "pt",
        "pp",
        "ch",
        "chaps",
        "figs",
        "nos",
        "sc",
        "feb",
        "apr",
        "sept",
        "oct",
        "nov",
        "dec",
        "inst",
        "ult",
        "prox",
        "maj",
        "adm",
        "insp",
        "ca",
        "gns",
        "gs",
        "phd",
        "th",
        "nd",
        "rd",
    ]
)
_WITH_A_NUMBER = frozenset(
    "no chap art fig sec in min jan mar jun jul aug sep".split()  # noqa: SIM905
)
_WITH_A_NAME = frozenset("hon rev col gen gov sen pres fr co inc".split())  # noqa: SIM905
_NUMERAL = re.compile(r"[IVXLCDM]{2,}|[ivxl]{2,}|[VX]")
_HEADING_NUMBER = re.compile(r"[IVXLC]+")
_AFTER_I = frozenset(("of", "and", "or", "to"))


@dataclass(frozen=True, slots=True)
class _Word:
    text: str
    """As written."""
    start: int
    end: int

    @property
    def key(self) -> str:
        return self.text.lower()


def doubtful_rewrites(page: str, spoken: str, *, heading: bool = False) -> tuple[Rewrite, ...]:
    """Return the words of ``page`` that ``spoken`` replaces for no reason visible here.

    A ``heading`` may begin with a number of one letter: 'I' or 'V. The Storm'.
    """
    page = re.sub(r"[’ʼ]", "'", page).replace("_", "").replace("ſ", "s")
    written, said = _words(page), _words(spoken)
    found = []
    matcher = SequenceMatcher(
        None, [word.key for word in written], [word.key for word in said], autojunk=False
    )
    for tag, w1, w2, s1, s2 in matcher.get_opcodes():
        if tag in ("equal", "insert"):
            continue
        stretch, instead = written[w1:w2], said[s1:s2]
        if "".join(w.key for w in stretch) == "".join(w.key for w in instead):
            continue  # 'E. F.' became 'EF'.
        words = [
            word
            for index, word in enumerate(stretch, w1)
            if not _has_reason(page, written, index, word)
            and not (heading and index == 0 and _HEADING_NUMBER.fullmatch(word.text))
        ]
        if words:
            found.append(
                Rewrite(
                    written=page[words[0].start : words[-1].end],
                    spoken=" ".join(word.text for word in instead),
                )
            )
    return tuple(found)


def _words(text: str) -> list[_Word]:
    return [_Word(match[0], match.start(), match.end()) for match in _TOKEN.finditer(text)]


def _has_reason(page: str, written: list[_Word], index: int, word: _Word) -> bool:
    before = written[index - 1].text if index else ""
    after = written[index + 1].text if index + 1 < len(written) else ""
    if word.key in _NEVER_WORDS or any(letter.isdigit() for letter in word.text):
        return True
    is_short = page[word.end : word.end + 1] == "."
    if word.text == "I":
        titled = before[:1].isupper() or before.lower() in _NEVER_WORDS
        return titled and (is_short or not (after[:1].islower() and after not in _AFTER_I))
    if len(word.text) == 1:
        return word.text != "a" or (is_short and after == "m")
    if _NUMERAL.fullmatch(word.text):
        return True
    if word.key in _WITH_A_NUMBER:
        return is_short and (_is_number(before) or _is_number(after))
    if word.key in _WITH_A_NAME:
        return is_short and (after[:1].isupper() or before[:1].isupper() or word.key == "co")
    return False


def _is_number(text: str) -> bool:
    return text[:1].isdigit() or _NUMERAL.fullmatch(text) is not None
