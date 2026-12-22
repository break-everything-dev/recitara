"""Names, dates and oaths the author left blank: 'Mr. B——, in the year 18—'."""

import re

from recitara.speechtext.english.context import MONTH, TITLES
from recitara.speechtext.english.numbers import cardinal
from recitara.speechtext.rules import Rule

_OATHS = {
    "dn": "damn",
    "dd": "damned",
    "dned": "damned",
    "dnation": "damnation",
    "dl": "devil",
    "hl": "hell",
    "by": "bloody",
    "gd": "God",
}
_DATE_BEFORE = re.compile(
    rf"\b(?:in|of|since|year|about|{MONTH},?|summer|winter|spring|autumn|\d(?:st|nd|rd|th),?)\s$"
)


def _oath(match: re.Match[str]) -> str:
    word = _OATHS.get((match[1] + match[2]).lower())
    if word is None:
        return match[0]
    return word.capitalize() if match[1].isupper() else word


def _date(match: re.Match[str]) -> str:
    # 'I am only 18—' is an interruption; 'in 18—' is a date.
    if match["dash"] == "—" and not _DATE_BEFORE.search(
        match.string, max(0, match.start() - 30), match.start()
    ):
        return match[0]
    decade = f" {cardinal(int(match['decade']) * 10)}" if match["decade"] else ""
    return f"{cardinal(int(match['century']))}{decade} blank"


RULES = (
    Rule("blank oath", re.compile(r"\b([dhbgDHBG])—+(n|d|ned|nation|l|y)\b"), _oath),
    Rule(
        "blank date",
        re.compile(r"(?<![\w.,£$])(?P<century>1[4-9])(?P<decade>[1-9])?(?P<dash>—+)(?!\w)"),
        _date,
    ),
    # A lone initial is how such a name is read. 'I——' is somebody being interrupted.
    Rule(
        "blank after a titled initial",
        re.compile(rf"\b({TITLES}\s+(?:de\s+)?[A-HJ-Z])—+(?!\w)"),
        lambda match: match[1],
    ),
    Rule(
        "blank after an initial",
        re.compile(r"(?<=[a-z]\s)([B-HJ-NP-Z])——(?!\w)"),
        lambda match: match[1],
    ),
    Rule("blank name", re.compile(rf"\b({TITLES})\s+——"), lambda match: f"{match[1]} Blank"),
    Rule("blank county", re.compile(r"——\s?(?=shire\b)"), lambda _: "blank-"),
    Rule("blank number", re.compile(r"——\s?(?:st|nd|rd|th)\b"), lambda _: "blank"),
    Rule(
        "blank place",
        re.compile(r"\b(?:(in|of|at|near|from)\s——(?=[\s,.;])|(to)\s——(?=[,.;]))"),
        lambda match: f"{match[1] or match[2]} blank",
    ),
)
