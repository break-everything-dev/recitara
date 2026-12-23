"""Words in capitals are a typographer's emphasis; engines take them for initials."""

import re

from recitara.speechtext.english.context import word_after, word_before
from recitara.speechtext.rules import Rule, vocabulary

# Said letter by letter, or as a word of their own, although they contain a vowel. Without a
# vowel ('BBC', 'HMS') no list is needed.
_SAID_AS_WORDS = vocabulary("AAA AWOL BAFTA NASA NATO OK UNESCO UNICEF")
NAMED_BY_LETTER = vocabulary(
    "AA ABC AGM CBE CEO CIA CIO DIY EEC EU FAO FAQ FBI GI HIV IBM IOU IQ IRA ITV MBE NAACP NYU "
    "OBE POW QED RAF RSPCA SOS UAE UCLA UFO UK USA USSR VIP YMCA YWCA"
)
_ACRONYMS = _SAID_AS_WORDS | NAMED_BY_LETTER | {"DNA", "TNT"}
_ALSO_WORDS = vocabulary("AC AD AI BA FA ID LA MA PA PE PIN RIP UN US")
"""Acronyms only if they stand out: 'the US', but not 'LET US GO' or 'he told US'."""
_ARTICLES = vocabulary("a an the every")
_WORDS_WITHOUT_VOWELS = re.compile(
    r"(?:S+H+|H+M+|PF+T*|P+S+T+|G+R+|B+R+|TSK|Z+|NTH|PH|"
    r"MRS?|DR|ST|LT|SGT|MT|FT|JR|SR|LTD|WM|VS)$"
)
_NUMERAL = re.compile(r"[IVX]+$|[IVXLCDM]{5,}$")
_WORD = re.compile(r"(?<![\w.])(?:[^\W\d_]{2,}|I(?='))(?:'[^\W\d_]+)*(?!\w)")


def _say(match: re.Match[str]) -> str:
    word = match[0]
    if not word.isupper() or _is_initials(word):
        return word
    before, after = word_before(match), word_after(match)
    if _stands_out(word, before, after):
        return word
    if word.startswith("I'"):
        return "I" + word[1:].lower()
    alone = before[:1].islower() and not after[:1].isupper()
    return word.lower() if alone else word[0] + word[1:].lower()


def _stands_out(word: str, before: str, after: str) -> bool:
    if word not in _ALSO_WORDS or (after.isupper() and len(after) > 1):
        return False
    return not before or before[-1] in ".0123456789" or before.lower() in _ARTICLES


def is_acronym(capitals: str) -> bool:
    """Whether these letters are known to stand for something."""
    return capitals in _ACRONYMS or capitals in _ALSO_WORDS


def _is_initials(word: str) -> bool:
    if word in _ACRONYMS or _NUMERAL.match(word):
        return True
    return not re.search("[AEIOUYÀ-ÝŒ]", word) and not _WORDS_WITHOUT_VOWELS.match(word)


CAPITALS = Rule("capitals", _WORD, _say)
