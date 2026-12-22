"""Shortened words and what they are short for."""

import re
from collections.abc import Callable

from recitara.speechtext.english.context import (
    MONTHS,
    NAME,
    continues_name,
    word_after,
    word_before,
)
from recitara.speechtext.rules import Rule, ends_sentence

# Never words in their own right, so they need no context.
_ALWAYS = {
    "Mr": "Mister",
    "Mrs": "Mrs",  # Engines know it; what they stumble over is the full stop.
    "Ms": "Ms",
    "Messrs": "Messers",
    "Dr": "Doctor",
    "Capt": "Captain",
    "Lieut": "Lieutenant",
    "Sergt": "Sergeant",
    "Sgt": "Sergeant",
    "Supt": "Superintendent",
    "Mme": "Madame",
    "Mlle": "Mademoiselle",
}
_ALWAYS_WITH_STOP = {
    "Prof": "Professor",
    "Revd": "Reverend",
    "Rt": "Right",
    "Cpl": "Corporal",
    "Pte": "Private",
    "MM": "Messieurs",
    "MS": "manuscript",
    "MSS": "manuscripts",
    "Thos": "Thomas",
    "Wm": "William",
    "Chas": "Charles",
    "Geo": "George",
    "Jas": "James",
    "Jno": "John",
    "Benj": "Benjamin",
    "Robt": "Robert",
}
# Words or names of their own unless a name follows.
_BEFORE_A_NAME = {
    "Hon": "Honourable",
    "Rev": "Reverend",
    "Col": "Colonel",
    "Gen": "General",
    "Maj": "Major",
    "Lt": "Lieutenant",
    "Adm": "Admiral",
    "Gov": "Governor",
    "Sen": "Senator",
    "Pres": "President",
    "Insp": "Inspector",
    "Ste": "Sainte",
    "Mt": "Mount",
    "Ft": "Fort",
    "Fr": "Father",
}
_AFTER_A_NAME = {
    "Esq": "Esquire",
    "Jr": "Junior",
    "Jun": "Junior",
    "Sr": "Senior",
    "Bros": "Brothers",
    "Ltd": "Limited",
    "Inc": "Incorporated",
}
# 'vol. i.' is a number; 'He said no. I left' is not, so some want a longer numeral.
_BEFORE_ANY_NUMERAL = {
    "Vol": "volume",
    "Vols": "volumes",
    "Bk": "book",
    "Sc": "scene",
    "Pt": "part",
    "Ch": "chapter",
    "Chap": "chapter",
    "Chaps": "chapters",
    "P": "page",
    "Pp": "pages",
}
_BEFORE_LONG_NUMERALS = {
    "No": "number",
    "Nos": "numbers",
    "Fig": "figure",
    "Figs": "figures",
    "Sec": "section",
    "Art": "article",
}
_BEFORE_A_NUMBER = _BEFORE_ANY_NUMERAL | _BEFORE_LONG_NUMERALS
_PHRASES = {
    r"etc\b\.?": "et cetera",
    r"&\s?c\.": "et cetera",
    r"viz\.": "namely",
    r"[Ii]\.\s?e\.": "that is",
    r"[Ee]\.\s?g\.": "for example",
    r"cf\.": "compare",
    r"q\.\s?v\.": "which see",
    r"ibid\.": "ibidem",
    r"vs\.": "versus",
    r"4to\b\.?": "quarto",
    r"8vo\b\.?": "octavo",
    r"m\.p\.h\.": "miles an hour",
}
_UNITS = {
    r"ft\.": ("foot", "feet"),
    r"in\.": ("inch", "inches"),
    r"yds?\.": ("yard", "yards"),
    r"lbs?\b\.?": ("pound", "pounds"),
    r"oz\b\.?": ("ounce", "ounces"),
    r"cwt\b\.?": ("hundredweight", "hundredweight"),
    r"hrs?\.": ("hour", "hours"),
    r"mins?\.": ("minute", "minutes"),
    r"km\b": ("kilometre", "kilometres"),
    r"cm\b": ("centimetre", "centimetres"),
    r"mm\b": ("millimetre", "millimetres"),
    r"kg\b": ("kilogram", "kilograms"),
    r"mph\b": ("mile an hour", "miles an hour"),
}


_PLACES = frozenset(("at", "in", "see", "house", "room", "box", "opus", "platform", "catalogue"))


def _any_of(words: dict[str, str]) -> str:
    return "|".join(sorted(words, key=len, reverse=True))


def _closing(match: re.Match[str], spoken: str) -> str:
    return spoken + ("." if match[0].endswith(".") and ends_sentence(match) else "")


def _name_follows(match: re.Match[str]) -> str:
    if not continues_name(word_after(match).lstrip("-")):
        return match[0]
    return _BEFORE_A_NAME[match[1].capitalize()]


def _saint_or_street(match: re.Match[str]) -> str:
    before, after = word_before(match), word_after(match)
    numbered = re.match(r"\d+(?:st|nd|rd|th|d)$", before) is not None
    named = before[:1].isupper() and before.lower() != "the"
    if after[:1].isupper() and not numbered and (continues_name(after) or not named):
        return "Saint"
    return _closing(match, "Street") if named or numbered else match[0]


def _company_or_county(match: re.Match[str]) -> str:
    before = word_before(match)
    if continues_name(before) or before == "and" or match.string[: match.start()].endswith("& "):
        return _closing(match, "Company")
    return "County" if continues_name(word_after(match)) else match[0]


def _numbered(match: re.Match[str]) -> str:
    if match[1] == "no" and word_before(match).lower() not in _PLACES:
        return match[0]  # 'Oh no. 5 more came.'
    word = _BEFORE_A_NUMBER[match[1].capitalize()]
    return (word.capitalize() if match[1][0].isupper() else word) + " "


def _monsieur(match: re.Match[str]) -> str:
    # 'John M. Keynes' has a middle name, 'said M. Dupin' has manners.
    return match[0] if continues_name(word_before(match)) else "Monsieur"


def _phrase(spoken: str) -> Callable[[re.Match[str]], str]:
    return lambda match: _closing(match, spoken)


def _unit(one: str, many: str) -> Callable[[re.Match[str]], str]:
    return lambda match: f"{match[1]} " + _closing(match, one if match[1] in "1½¼¾" else many)


RULES = (
    Rule(
        "title",
        re.compile(rf"\b({_any_of(_ALWAYS)})\b\.?(?=[\s,;:)—?!”\"]|'s|$)"),
        lambda match: _ALWAYS[match[1]],
    ),
    Rule(
        "title",
        re.compile(rf"\b({_any_of(_ALWAYS_WITH_STOP)})\.(?=[\s,;:)—-]|$)"),
        lambda match: _ALWAYS_WITH_STOP[match[1]],
    ),
    Rule("title", re.compile(rf"\b({_any_of(_BEFORE_A_NAME)})\.(?=\s|-)"), _name_follows),
    Rule("saint or street", re.compile(r"\bSt\b\.?"), _saint_or_street),
    Rule(
        "monsieur",
        re.compile(rf"(?<![A-Z]\.\s)\bM\.(?=\s(?:de\s|du\s|le\s|d')?{NAME}\w)"),
        _monsieur,
    ),
    Rule(
        "after a name",
        re.compile(rf"\b({_any_of(_AFTER_A_NAME)})\."),
        lambda match: _closing(match, _AFTER_A_NAME[match[1]]),
    ),
    Rule("company or county", re.compile(r"\bCo\."), _company_or_county),
    Rule(
        "before a number",
        re.compile(rf"\b({_any_of(_BEFORE_ANY_NUMERAL)})\.\s?(?=\d|[ivxl]+\b)", re.IGNORECASE),
        _numbered,
    ),
    Rule(
        "before a number",
        re.compile(
            rf"\b({_any_of(_BEFORE_LONG_NUMERALS)})\.\s?(?=\d|(?-i:[IVX]{{2,}})\b)", re.IGNORECASE
        ),
        _numbered,
    ),
    *(
        Rule("phrase", re.compile(rf"(?<!\w){written}(?!\w)"), _phrase(spoken))
        for written, spoken in _PHRASES.items()
    ),
    Rule("versus", re.compile(rf"(?<=\w\s)v\.(?=\s{NAME})"), lambda _: "versus"),
    Rule("circa", re.compile(r"\bca?\.\s?(?=\d{3,4}\b)"), lambda _: "circa "),
    *(
        Rule(
            "unit", re.compile(rf"(?<![\w£$])([\d,]*\.?\d+[½¼¾]?|[½¼¾])\s?{written}"), _unit(*said)
        )
        for written, said in _UNITS.items()
    ),
    Rule(
        "month",
        re.compile(
            rf"\b({_any_of(MONTHS)})\.(?=,?\s\d)"
            rf"|(?:(?<=\d\s)|(?<=\d(?:st|nd|rd|th)\s))({_any_of(MONTHS)})\b\.?"
        ),
        lambda match: MONTHS[match[1] or match[2]],
    ),
    Rule("per cent", re.compile(r"\bper cent\.(?=\s[a-z]|[,;:])"), lambda _: "per cent"),
    Rule(
        "this or last month",
        re.compile(r"(?<=\d(?:st|nd|rd|th)\s)(inst|ult|prox)\."),
        lambda match: {"inst": "instant", "ult": "ultimo", "prox": "proximo"}[match[1]],
    ),
)
