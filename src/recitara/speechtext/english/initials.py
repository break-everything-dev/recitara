"""Letters with full stops: 'E. F. Benson', 'the U.S.A.', 'Ph.D.', '3 p.m.'.

The full stops have to go, because engines hear each as the end of a sentence. Letters are
joined, 'EF Benson', because engines read a lone 'A' as the article.
"""

import re

from recitara.speechtext.english.capitals import is_acronym
from recitara.speechtext.english.context import NAME, continues_name, word_after, word_before
from recitara.speechtext.rules import Rule, ends_sentence, vocabulary

_WORDS = vocabulary(
    "AH AN AS AT BE BY DO GO HA HE HI HO IF IN IS IT LO ME MY NO OF OH ON OR SO TO UP WE"
)


def _joined(match: re.Match[str]) -> str:
    if match[0].startswith("I. ") and word_before(match)[:1].islower():
        return match[0]  # 'So did I. A. Conan Doyle came too.'
    letters = re.sub(r"[\s.-]", "", match[0])
    if letters in _WORDS:
        letters = " ".join(letters).replace("A ", "A, ")
    after = word_after(match)
    if len(letters) > 2 and set(letters) & set("AEIOU") and not is_acronym(letters):
        # Together, 'C.A.T.' would be an animal. The initials of a name are said without a pause.
        letters = ("-" if continues_name(after) else ", ").join(letters)
    stop = "." if ends_sentence(match) and not continues_name(after) else ""
    return letters + stop


def _one_by_one(match: re.Match[str]) -> str:
    """'W-R-I-G-H-T' is read letter by letter, with time to write it down."""
    letters = match[0].split("-")
    if len({letter.lower() for letter in letters}) == 1:
        return match[0]  # 'I-I-I don't know' is no spelling.
    return ", ".join(letters)


def _single(match: re.Match[str]) -> str:
    letter, after = match[1], word_after(match)
    in_a_name = continues_name(after) and (letter != "I" or word_before(match)[:1].isupper())
    if not in_a_name and not after[:1].islower():
        return match[0]
    return "A," if letter == "A" else letter


RULES = (
    Rule("spelling", re.compile(r"(?<![\w'’-])[^\W\d_](?:-[^\W\d_]){2,}(?![\w'’-])"), _one_by_one),
    Rule(
        "degree",
        re.compile(r"(?<![A-Z]\.)\b(Ph|LL|D|M|B)\.\s?(D|B|A|Sc|Litt|Phil)\.(?=[\s,;)]|$)"),
        _joined,
    ),
    Rule("before or after noon", re.compile(r"\b[ap]\.\s?m\."), lambda m: _joined(m).upper()),
    Rule("initials", re.compile(r"\b(?:[A-Z]\.[\s-]?)+[A-Z]\."), _joined),
    Rule("initial", re.compile(rf"\b([A-Z])\.(?=\s(?:{NAME}|[a-z]))"), _single),
    Rule("initial", re.compile(r"\b([A-Z])\.(?=[,;:]|'s)"), lambda match: match[1]),
)
