"""Every other number, and the signs that go with numbers."""

import re
import unicodedata
from fractions import Fraction

from recitara.speechtext.english.context import word_after, word_before
from recitara.speechtext.english.numbers import cardinal, decimal, digits, ordinal, plural, whole
from recitara.speechtext.rules import Rule

_GLYPHS = "½⅓⅔¼¾⅕⅖⅗⅘⅙⅚⅐⅛⅜⅝⅞⅑⅒"
_DENOMINATORS = frozenset((2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 16, 20, 32, 64, 100))
_NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)"


def _part(fraction: Fraction, *, after_whole: bool) -> str:
    top, bottom = fraction.numerator, fraction.denominator
    if bottom == 2:
        return "a half" if after_whole else "half"
    name = "quarter" if bottom == 4 else ordinal(bottom)
    if top == 1:
        return f"{'a' if after_whole else 'one'} {name}"
    return f"{cardinal(top)} {plural(name)}"


def _glyph(match: re.Match[str]) -> str:
    fraction = Fraction(unicodedata.numeric(match["glyph"])).limit_denominator(12)
    if not match["whole"]:
        return _part(fraction, after_whole=False)
    return f"{whole(match['whole'])} and {_part(fraction, after_whole=True)}"


def _slashed(match: re.Match[str]) -> str:
    top, bottom = int(match["top"]), int(match["bottom"])
    # '2/6' and '7/6' are prices, two shillings and six; nobody writes a third like that.
    is_fraction = 0 < top < bottom and Fraction(top, bottom).denominator == bottom
    if not is_fraction or (bottom not in _DENOMINATORS and not match["whole"]):
        return match[0].replace("/", " ")
    if match["whole"]:
        return f"{whole(match['whole'])} and {_part(Fraction(top, bottom), after_whole=True)}"
    return _part(Fraction(top, bottom), after_whole=False)


def _ordinal(match: re.Match[str]) -> str:
    return ordinal(int(match[1].replace(",", "")))


def _range(match: re.Match[str]) -> str:
    first, last = (int(match[n].replace(",", "")) for n in (1, 2))
    # '5-3' is a score, not a range.
    return f"{match[1]} {'to ' if first < last else ''}{match[2]}"


def _house_number(match: re.Match[str]) -> str:
    number, letter = match[1], match[2].upper()
    if len(number) == 3 and number[1] != "0":
        return f"{cardinal(int(number[0]))} {cardinal(int(number[1:]))} {letter}"
    return f"{whole(number)} {letter}"


def _degrees(match: re.Match[str]) -> str:
    spoken = (
        "degree"
        if re.search(r"(?<!\d)1$", match.string[max(0, match.start() - 4) : match.start()])
        else "degrees"
    )
    scale = {"F": " Fahrenheit", "C": " Celsius"}.get(match["scale"] or "", "")
    minutes = f" {match['minutes']} minutes" if match["minutes"] else ""
    seconds = f" {match['seconds']} seconds" if match["seconds"] else ""
    return f" {spoken}{scale}{minutes}{seconds}"


def _point(match: re.Match[str]) -> str:
    # 'a .45' is a gun, '.45' anywhere else a quantity.
    if word_before(match).lower() == "a" and len(match[0]) == 3 and not word_after(match).isdigit():
        return cardinal(int(match[0][1:]))
    return decimal(match[0])


RULES = (
    Rule("telephone", re.compile(r"(?<![\w-])(\d{3})-(\d{4})(?![\w-])"), lambda m: digits(m[0])),
    Rule(
        "ordinal",
        re.compile(rf"(?<![\w.,/])({_NUMBER})(?:(?i:st|nd|rd|th)|(?<=[23])d)\b"),
        _ordinal,
    ),
    Rule("fraction", re.compile(rf"(?:(?P<whole>{_NUMBER})\s?)?(?P<glyph>[{_GLYPHS}])"), _glyph),
    Rule(
        "fraction",
        re.compile(
            rf"(?<![\w/.,])(?:(?P<whole>{_NUMBER})[\s-])?(?P<top>\d{{1,2}})[/⁄](?P<bottom>\d{{1,3}})"
            r"(?![\w/])"
        ),
        _slashed,
    ),
    Rule(
        "range",
        re.compile(rf"({_NUMBER})\s?%\s?[-–—]\s?(?={_NUMBER}\s?%)"),
        lambda m: f"{m[1]} to ",
    ),
    Rule("range", re.compile(rf"(?<![\w.,-])({_NUMBER})\s?[-–—]\s?({_NUMBER})(?![\w-])"), _range),
    Rule(
        # '62o 17′' is what is left of a degree sign in a plain text file.
        "degrees",
        re.compile(
            r"(?:\s?°|(?<=\d)o(?=\s\d+\s?′))(?:\s?(?P<scale>[FC])\b)?"
            r"(?:\s?(?P<minutes>\d+)\s?[′'](?:\s?(?P<seconds>\d+)\s?[″\"])?)?"
        ),
        _degrees,
    ),
    Rule("per cent", re.compile(r"\s?%"), lambda _: " per cent"),
    Rule(
        "height",
        re.compile(r"(?<![\w.])(?<!°\s)(?<!°)([1-8])['′]\s?(\d|1[01])[\"″](?!\w)"),
        lambda match: f"{match[1]} foot {match[2]}",
    ),
    Rule("list", re.compile(r"(?<=\d),(?=\d{1,2}(?!\d))"), lambda _: ", "),
    Rule("outline", re.compile(r"\b\d+(?:\.\d+){2,}\b"), lambda m: m[0].replace(".", " point ")),
    Rule("minus", re.compile(r"(?<![^\s(])-(?=\d)"), lambda _: "minus "),
    Rule("several", re.compile(r"\b(\d{1,2})s\b"), lambda m: plural(cardinal(int(m[1])))),
    Rule("house number", re.compile(r"\b(\d{1,4})([A-Za-z])\b(?!')"), _house_number),
    Rule(
        "letters and digits", re.compile(r"(?<=[^\W\d_])(?=\d)|(?<=\d)(?=[^\W\d_])"), lambda _: " "
    ),
    Rule("decimal", re.compile(rf"(?<![\w.]){_NUMBER}\.\d+(?![.\d])"), lambda m: decimal(m[0])),
    Rule("decimal", re.compile(r"(?<![\w.])\.\d+"), _point),
    Rule("number", re.compile(_NUMBER), lambda match: whole(match[0])),
)
