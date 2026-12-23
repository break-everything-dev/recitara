"""English, British by preference, with an ear for the nineteenth century.

The order matters. Capitals come first so that every later rule can tell names from other
words; money and dates come before plain numbers, which take whatever is left.
"""

from recitara.speechtext.english import (
    abbreviations,
    blanks,
    dates,
    initials,
    money,
    numerals,
    roman,
    stammering,
    symbols,
)
from recitara.speechtext.english.capitals import CAPITALS
from recitara.speechtext.english.spelling import comparable
from recitara.speechtext.rules import Language

ENGLISH = Language(
    rules=(
        CAPITALS,
        *blanks.RULES,
        *stammering.RULES,
        *abbreviations.RULES,
        *roman.RULES,
        *initials.RULES,
        *money.RULES,
        *dates.RULES,
        *symbols.RULES,
        *numerals.RULES,
        *symbols.LEFTOVERS,
    ),
    heading_rules=roman.HEADING_RULES,
    comparable=comparable,
    fluent=stammering.fluent,
)
