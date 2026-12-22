"""Roman numerals, but only where nothing else can be meant.

'I' is nearly always the narrator talking about himself, so the evidence has to be strong.
"""

import re

from recitara.speechtext.english.context import NAME, continues_name, word_after, word_before
from recitara.speechtext.english.numbers import cardinal, ordinal, year
from recitara.speechtext.rules import Rule

_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
_CANONICAL = re.compile(r"(?=.)M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")
_ALWAYS_NUMBERED = "Chapter|Chapters|Canto|Stave|Volume|Volumes|Psalm|Appendix|Page|Pages"
_OFTEN_NUMBERED = (
    "Book|Books|Part|Parts|Act|Acts|Scene|Section|Letter|Lecture|Lesson|Plate|Figure|Number|"
    "Numbers|Article|Division|Phase|Type|Class|World War|Fit|Verse"
)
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
_ONE_WORD_AFTER = frozenset(("of", "and", "or", "to"))


def value_of(numeral: str) -> int | None:
    """Return the number, or ``None`` if ``numeral`` is not a properly formed one."""
    letters = numeral.upper()
    if _CANONICAL.match(letters) is None:
        return None
    values = [_VALUES[letter] for letter in letters]
    pairs = zip(values, [*values[1:], 0], strict=True)
    return sum(-value if value < following else value for value, following in pairs)


def _is_pronoun(label: str, after: str) -> bool:
    """Tell 'In Part I, we' from 'For my part I, too' and 'the Book I read'."""
    if label[0].islower():
        return True
    in_doubt = label not in _ALWAYS_NUMBERED.split("|")
    return in_doubt and after[:1].islower() and after not in _ONE_WORD_AFTER


def _numbered(match: re.Match[str]) -> str:
    label, numeral = match["label"], match["numeral"]
    value = value_of(numeral)
    after = word_after(match)
    stopped = match[0].endswith(".")
    if value is None or (numeral == "I" and not stopped and _is_pronoun(label, after)):
        return match[0]
    # 'CHAPTER I THE STORM' on two lines has no full stop between number and title.
    stop = "." if after[:1].isupper() and value_of(after) is None else ""
    return f"{label} {cardinal(value)}{stop}"


def _regnal(match: re.Match[str]) -> str:
    name, numeral = match["name"], match["numeral"]
    value = value_of(numeral)
    before, after = word_before(match), word_after(match)
    crowned = before in _CROWNS.split("|")
    if name in _MONARCHS.split("|"):
        # 'When Charles I loved died' is about me.
        stopped = match[0].endswith(".")
        sure = crowned or stopped or numeral != "I" or not after or after in _ONE_WORD_AFTER
    else:  # 'King Zog II', or 'Thurston Howell III' the grandson.
        heir = continues_name(before) and numeral in ("II", "III", "IV") and not after[:1].isupper()
        sure = crowned or heir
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
            rf"\b(?P<label>(?i:{_ALWAYS_NUMBERED}|{_OFTEN_NUMBERED}))\s"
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
