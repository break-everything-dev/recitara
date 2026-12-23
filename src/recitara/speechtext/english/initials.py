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
    elif len(letters) > 2 and set(letters) & set("AEIOU") and not is_acronym(letters):
        letters = "-".join(letters)  # Together, 'C.A.T.' would be an animal.
    after = word_after(match)
    stop = "." if ends_sentence(match) and not continues_name(after) else ""
    return letters + stop


def _single(match: re.Match[str]) -> str:
    letter, after = match[1], word_after(match)
    in_a_name = continues_name(after) and (letter != "I" or word_before(match)[:1].isupper())
    if not in_a_name and not after[:1].islower():
        return match[0]
    return "A," if letter == "A" else letter


RULES = (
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
