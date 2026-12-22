"""Times of day, days of the month, and years."""

import re

from recitara.speechtext.english.context import MONTH, word_before
from recitara.speechtext.english.numbers import cardinal, ordinal, plural, whole, year
from recitara.speechtext.rules import Rule, vocabulary

_PLURAL_THING = re.compile(
    r"\s(?!(?:is|was|as|has|his|this|its|us|yes|years|always|perhaps|thus|besides)\b)"
    r"(?:[a-z]+s|men|people|feet|women|children|sheep|head|horse)\b"
)
_YEAR_BEFORE = vocabulary(
    "in of since year until till from to by before after about around circa during ad spring "
    "summer autumn fall winter"
)


def _clock(match: re.Match[str]) -> str:
    hour, minutes = int(match["hour"]), int(match["minutes"])
    if hour > 24:
        return match[0]
    if minutes:
        return f"{cardinal(hour)} {'oh ' if minutes < 10 else ''}{cardinal(minutes)}"
    half_day_follows = re.match(r"\s?[AP]M\b", match.string[match.end() :])
    return cardinal(hour) + ("" if half_day_follows or hour > 12 else " o'clock")


def _day(match: re.Match[str]) -> str:
    day = int(match["day"])
    return match[0] if not 1 <= day <= 31 else f"{match['month']} {ordinal(day)}"


def _day_before_month(match: re.Match[str]) -> str:
    day = int(match["day"])
    if not 1 <= day <= 31:
        return match[0]
    before = word_before(match).lower()
    return f"{'' if before == 'the' else 'the '}{ordinal(day)} of {match['month']}"


def _year(match: re.Match[str]) -> str:
    number = int(match[1])
    counted = _PLURAL_THING.match(match.string, match.end()) is not None
    dated = word_before(match).lower() in _YEAR_BEFORE or _MONTH_BEFORE.search(
        match.string, 0, match.start()
    )
    if 1100 <= number <= 1999 and (dated or not counted or number % 100 == 0):
        return year(number)
    if dated and not counted and (1010 <= number < 1100 or 2010 <= number <= 2100):
        return year(number)
    return match[0]


def _decade(match: re.Match[str]) -> str:
    number = int(match[1])
    return plural(cardinal(number) if number < 100 or number % 1000 == 0 else year(number))


def _years(match: re.Match[str]) -> str:
    first, last = match[1], match[2]
    until = first[: -len(last)] + last
    if not int(first) < int(until) <= 2100 or int(first) < 1000:
        return match[0]
    return f"{year(int(first))} to {year(int(last)) if len(last) == 4 else whole(last)}"


_MONTH_BEFORE = re.compile(rf"\b{MONTH}(?:\s\w+)?,?\s$")
_NOT_A_MEASURE = (
    r"(?!\d)(?!\s?(?:%|°|per\b|inch|mile|feet|foot|yard|metre|times|pound|dollar|million|billion))"
)

RULES = (
    # Without a number in front, 'am' is a word.
    Rule("half day", re.compile(r"(?<=\d)\s?([AaPp])[Mm]\b"), lambda m: f" {m[1].upper()}M"),
    Rule(
        "time",
        re.compile(r"(?<![\w.:£$])(?P<hour>\d{1,2}):(?P<minutes>[0-5]\d)(?![\d:])"),
        _clock,
    ),
    Rule(
        "time",
        re.compile(
            r"(?<![\w.:£$])(?P<hour>\d{1,2})\.(?P<minutes>[0-5]\d)(?=\s?[AaPp]\.?\s?[Mm]\b)"
        ),
        _clock,
    ),
    Rule(
        "time",
        re.compile(
            r"(?:(?<=\bat\s)|(?<=\btill\s)|(?<=\buntil\s)|(?<=\bbefore\s)|(?<=\bafter\s))"
            rf"(?P<hour>\d{{1,2}})\.(?P<minutes>[0-5]\d){_NOT_A_MEASURE}"
        ),
        _clock,
    ),
    Rule(
        "time",
        re.compile(
            r"(?P<hour>(?<![\w.])\d{1,2})\.(?P<minutes>[0-5]\d)"
            r"(?=\s(?:train|express|from|mail|boat|bus|up|down)\b)"
        ),
        _clock,
    ),
    Rule(
        "date",
        re.compile(
            rf"(?<!\d\s)\b(?P<month>{MONTH})\s(?P<day>\d{{1,2}})(?:st|nd|rd|th|d)?\b"
            r"(?![:.]\d|\s?[AP]M\b|\so'clock)"
        ),
        _day,
    ),
    Rule(
        "date",
        re.compile(rf"(?<![\w.,£$-])(?P<day>\d{{1,2}})\s(?P<month>{MONTH})\b"),
        _day_before_month,
    ),
    Rule(
        "years", re.compile(r"(?<![\w.,£$-])(\d{4})\s?[-–—]\s?(\d{4}|\d{1,2})(?!\w|[.,]\d)"), _years
    ),
    Rule("decade", re.compile(r"(?<![\w.,£$])'?(\d{2,4})(?<=0)'?s\b"), _decade),
    Rule("year", re.compile(r"(?<![\w.,£$/-])(\d{4})(?![\w/]|[.,]\d|\s?[%°])"), _year),
)
