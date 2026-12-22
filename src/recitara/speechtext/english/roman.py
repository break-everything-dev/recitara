"""Roman numerals, but only where nothing else can be meant.

'I' is nearly always the narrator talking about himself, so the evidence has to be strong.
"""

import re

from recitara.speechtext.english.context import (
    NAME,
    continues_name,
    is_pronoun_i,
    word_after,
    word_before,
)
from recitara.speechtext.english.numbers import cardinal, ordinal, year
from recitara.speechtext.rules import Rule, vocabulary

_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
_CANONICAL = re.compile(r"(?=.)M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")
_IN_ORDER = (
    "Chapter|Chapters|Canto|Stave|Volume|Volumes|Psalm|Page|Pages|Book|Books|Part|Parts|Act|Acts|"
    "Scene|Lecture|Lesson|Number|Numbers|World War|Fit|Verse"
)
_BY_LETTER_TOO = "Appendix|Section|Letter|Plate|Figure|Article|Division|Phase|Type|Class"
"""'Figure V' may be the fifth, but 'Letter C' and 'Class C' have nothing to do with 100."""
_MONARCHS = (
    "Abdul|Alexander|Alfonso|Benedict|Boniface|Carlos|Catherine|Charles|Christian|Clement|"
    "Constantine|Edward|Elizabeth|Ferdinand|Francis|Frederick|George|Gregory|Gustavus|Henri|"
    "Henry|Humbert|Innocent|Ivan|James|John|Joseph|Julius|Leo|Leopold|Louis|Mary|Napoleon|"
    "Nicholas|Oscar|Otto|Paul|Peter|Philip|Pius|Ptolemy|Rameses|Ramses|Richard|Robert|Selim|"
    "Sixtus|Umberto|Urban|Victor|Wilhelm|William"
)
_CROWNS = "King|Queen|Emperor|Empress|Pope|Tsar|Czar|Kaiser"
# Victorian printers put a full stop after every numeral: 'Henry VIII. was'.
_OLD_STOP = r"(?:\.(?=\s[a-z]|[,;:]))?"
# 'Henry V. Stevens' is no king.
_INITIAL = re.compile(rf"[IVX]\.\s(?!(?:The|A|He|She|It|In)\b){NAME}")
_A_SERIES = re.compile(r"\s(?:and|or|to)\s[IVX]+\b")
_OF_A_COUNTRY = re.compile(r"'s\b|\)|\sof\s[A-Z]")
_MANY = 9
_LONG_LINES = vocabulary(
    "Alfonso Benedict Boniface Charles Christian Clement Gregory Innocent John Leo Louis Pius "
    "Ptolemy Rameses Ramses"
)
"""Names of which there were more than nine, such as the popes'."""


def value_of(numeral: str) -> int | None:
    """Return the number, or ``None`` if ``numeral`` is not a properly formed one."""
    letters = numeral.upper()
    if _CANONICAL.match(letters) is None:
        return None
    values = [_VALUES[letter] for letter in letters]
    pairs = zip(values, [*values[1:], 0], strict=True)
    return sum(-value if value < following else value for value, following in pairs)


def _is_no_number(match: re.Match[str], after: str) -> bool:
    """Tell 'Part I. The Storm' from 'for my part I, too', 'the Book I read' and 'Class C'."""
    label, numeral = match["label"], match["numeral"]
    if len(numeral) > 1 or numeral.islower():
        return False
    if label.title() in _BY_LETTER_TOO.split("|") or numeral in "CDM":
        return match.start() > 0 or numeral in "CDM"
    if numeral != "I" or match[0].endswith("."):
        return False
    return label[0].islower() or (
        is_pronoun_i(numeral, after) and not _A_SERIES.match(match.string, match.end())
    )


def _numbered(match: re.Match[str]) -> str:
    label, numeral = match["label"], match["numeral"]
    value = value_of(numeral)
    after = word_after(match)
    if value is None or _is_no_number(match, after):
        return match[0]
    # 'CHAPTER I THE STORM' on two lines has no full stop between number and title.
    stop = "." if after[:1].isupper() and value_of(after) is None else ""
    return f"{label} {cardinal(value)}{stop}"


def _regnal(match: re.Match[str]) -> str:
    name, numeral = match["name"], match["numeral"]
    value = value_of(numeral)
    before, after = word_before(match), word_after(match)
    crowned = before in _CROWNS.split("|")
    ends_there = re.match(r"\.\s+[A-Z]", match.string[match.end() : match.end() + 4]) is not None
    if name in _MONARCHS.split("|"):
        # 'When Charles I loved died' and 'With James I, too, went' are about me.
        proven = crowned or match[0].endswith(".") or _OF_A_COUNTRY.match(match.string, match.end())
        plausible = value is not None and (value <= _MANY or name in _LONG_LINES)
        sure = proven or (plausible and numeral != "I")
    else:  # 'King Zog II', or 'Thurston Howell III' the grandson.
        heir = continues_name(before) and numeral in ("II", "III", "IV")
        sure = crowned or (heir and not after[:1].isupper() and not ends_there)
    if value is None or not sure or _INITIAL.match(match.string, match.start("numeral")):
        return match[0]
    return f"{name} the {ordinal(value).capitalize()}"


def _list_number(match: re.Match[str]) -> str:
    value = value_of(match["numeral"])
    return match[0] if value is None else cardinal(value).capitalize()


def _range(match: re.Match[str]) -> str:
    first, last = value_of(match[2]), value_of(match[3])
    if first is None or last is None:
        return match[0]
    return f"{match[1]} {cardinal(first)} to {cardinal(last)}"


def _year(match: re.Match[str]) -> str:
    value = value_of(match[0])
    return match[0] if value is None else year(value)


HEADING_RULES = (
    Rule(
        # 'I', 'IV.', 'V. The Storm': in a heading these are numbers.
        "numbered heading",
        re.compile(r"^(?P<numeral>[IVXLCivxlc]+)(?=\.?$|[.:]|\s?—)"),
        _list_number,
    ),
)

RULES = (
    # No English word of five letters is also a proper Roman numeral.
    Rule("printed year", re.compile(r"\bM[IVXLCDM]{4,}\b"), _year),
    Rule(
        "numbered parts",
        re.compile(r"\b(pages|chapters|verses)\s([ivxl]+|[IVXL]+)\s?[-–—]\s?([ivxl]+|[IVXL]+)\b"),
        _range,
    ),
    Rule(
        "numbered part",
        re.compile(
            rf"\b(?P<label>(?i:{_IN_ORDER}|{_BY_LETTER_TOO}))\s"
            rf"(?P<numeral>[IVXLC]+)\b(?!['’]){_OLD_STOP}"
        ),
        _numbered,
    ),
    Rule(
        "numbered part",
        re.compile(
            r"\b(?P<label>chapters?|volumes?|pages?|cantos?|psalm|book|act|scene|part)\s"
            rf"(?P<numeral>[ivxl]{{2,}}|[ivxl](?=[.,;:)]))(?!\w){_OLD_STOP}"
        ),
        _numbered,
    ),
    Rule(
        "monarch",
        re.compile(rf"\b(?P<name>[A-Z][a-zé]+)\s(?P<numeral>[IVX]+)\b(?!['’](?!s)){_OLD_STOP}"),
        _regnal,
    ),
    Rule(
        "numbered heading",
        re.compile(r"^(?P<numeral>[IVXL]{2,})(?=\.?$|\.\s|\.?\s?—)"),
        _list_number,
    ),
)
