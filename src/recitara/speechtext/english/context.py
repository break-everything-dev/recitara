"""Clues from the neighbourhood that decide how an abbreviation or number is read."""

import re

from recitara.speechtext.rules import vocabulary

SENTENCE_STARTERS = vocabulary(
    "a about above after again against ah alas all almost already also although always am among "
    "an and another any anyhow anything are aren't as ask at away aye back be because been before "
    "behind being believe besides better between beyond both bring but by call can can't "
    "certainly clear come coming could couldn't damn dead dear did didn't do does doesn't don't "
    "down during each early either enough even ever every everybody everyone everything excellent "
    "except excuse far finally find first for forgive fortunately from get give go going good got "
    "had half has hasn't have haven't having he hear he'd he'll help hence her here here's hers "
    "he's hey his how however hush i i'd if i'll i'm in indeed instantly instead into is isn't it "
    "it'll its it's i've just keep know last later leave let let's like listen look looking make "
    "many maybe me meanwhile might more moreover most much must my nay near nearly neither never "
    "nevertheless next no nobody none nor not nothing now of off often oh on once one only open "
    "or other others our out outside over pardon people perhaps please possibly pray presently "
    "put quick quite rather read really remember right run said saw say says see seeing seems "
    "send several shall she she'd she'll she's should show shut silence since sit so some "
    "somebody somehow someone something sometimes soon speak stand stay still stop such suddenly "
    "suppose sure surely take talk tell ten than thank thanks that that's the their then there "
    "therefore there's these they they'd they'll they're they've think this those thou though "
    "three through thus till to together too towards try turn turning two under unless until up "
    "upon us very wait walk was wasn't watch we we'd well we'll were we're weren't we've what "
    "whatever what's when whenever where whereas whether which while who whom who's whose why "
    "will with within without won't would wouldn't yes yesterday yet you you'd you'll your you're "
    "yours you've"
)
"""Words that, capitalised, begin a sentence rather than continue a name. Collected from what
follows a full stop in 28 novels; words that are also surnames, like 'White', are left out."""

NAME = r"[A-ZÀ-ÖØ-ÞŒ][\w'-]*"
"""A capitalised word."""

MONTHS = {
    "Jan": "January",
    "Feb": "February",
    "Mar": "March",
    "Apr": "April",
    "Jun": "June",
    "Jul": "July",
    "Aug": "August",
    "Sep": "September",
    "Sept": "September",
    "Oct": "October",
    "Nov": "November",
    "Dec": "December",
}
MONTH = "(?:January|February|March|April|May|June|July|August|September|October|November|December)"

TITLES = (
    r"(?:Mr|Mrs|Ms|Miss|Mister|Messrs|Dr|Doctor|Sir|Lord|Lady|Madame?|Mme|Mlle|Monsieur|"
    r"Captain|Capt|Colonel|Col|General|Gen|Major|Lieutenant|Lieut|Count|Countess|Baron|"
    r"Baroness|Duke|Duchess|Prince|Princess|Professor|Prof|Father|Aunt|Uncle|M)\.?"
)

_NEARBY = 60
_WORD_BEFORE = re.compile(r"([\w'.-]+)[\s\"“‘(]*$")
_WORD_AFTER = re.compile(r"[\s\"“‘(]*([\w'-]+)")


def word_before(match: re.Match[str]) -> str:
    """Return the word just before the match, or ''."""
    # A paragraph can be a whole chapter long; what matters is close by.
    found = _WORD_BEFORE.search(match.string, max(0, match.start() - _NEARBY), match.start())
    return found[1] if found else ""


def word_after(match: re.Match[str]) -> str:
    """Return the word just after the match, or ''. Punctuation in between hides it."""
    found = _WORD_AFTER.match(match.string, match.end())
    return found[1] if found else ""


def is_pronoun_i(numeral: str, after: str) -> bool:
    """Whether 'I' is somebody speaking: 'the Book I read', but not 'Book I of three'."""
    return numeral == "I" and after[:1].islower() and after != "of"


def continues_name(word: str) -> bool:
    """Whether ``word`` looks like the next part of a name rather than a new sentence."""
    return word[:1].isupper() and word.lower() not in SENTENCE_STARTERS
