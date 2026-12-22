"""Words in capitals are a typographer's emphasis; engines take them for initials."""

import re

from recitara.speechtext.english.context import word_after, word_before
from recitara.speechtext.rules import Rule, vocabulary

# Said letter by letter, or as a word of their own, although they contain a vowel. Without a
# vowel ('BBC', 'HMS') no list is needed.
_ACRONYMS = vocabulary(
    "AA AAA ABC AC AD AI AM AWOL BA BAFTA BBC CEO CIA CIO DIY DNA EEC EU FA FAO FAQ FBI HIV "
    "IBM ID IOU IQ IRA ITV LA MA NAACP NASA NATO NYU OBE OK PA PE PIN RAF RIP RSPCA SOS TNT "
    "UAE UCLA UFO UK UN UNESCO UNICEF USA USSR VIP YMCA YWCA"
)
_WORDS_WITHOUT_VOWELS = re.compile(
    r"(?:S+H+|H+M+|PF+T*|P+S+T+|G+R+|B+R+|TSK|Z+|NTH|PH|"
    r"MRS?|DR|ST|LT|SGT|MT|FT|JR|SR|LTD|WM|VS)$"
)
_NUMERAL = re.compile(r"[IVX]+$")
_WORD = re.compile(r"(?<![\w.])[^\W\d_]{2,}(?:'[^\W\d_]+)*(?!\w)")


def _say(match: re.Match[str]) -> str:
    word = match[0]
    if not word.isupper() or _is_initials(word):
        return word
    if word.startswith("I'"):
        return "I" + word[1:].lower()
    before, after = word_before(match), word_after(match)
    alone = before[:1].islower() and not after[:1].isupper()
    return word.lower() if alone else word[0] + word[1:].lower()


def _is_initials(word: str) -> bool:
    if word in _ACRONYMS or _NUMERAL.match(word):
        return True
    return not re.search("[AEIOUYÀ-ÝŒ]", word) and not _WORDS_WITHOUT_VOWELS.match(word)


CAPITALS = Rule("capitals", _WORD, _say)
