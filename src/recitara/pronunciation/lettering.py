"""Letters that a text names on purpose: 'Ps and Qs', 'V-I-R', 'the MPs', 'a capital N'.

A reader may say a word wrongly but never spells it out, unless the text itself has somebody go
letter by letter. So these have to be found as surely as the words that must not be spelt.
Speech engines name most of them by themselves. They fail at plurals ('Ps' is read "pee ess"), at
'A' among other letters, at letters with an accent, and at some initials ('IQ' becomes "ick").
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass

from recitara.pronunciation.initials import spelt_out
from recitara.pronunciation.likeness import distance
from recitara.pronunciation.sounds import SPACE, Phone, Phones
from recitara.pronunciation.suggesting import consonants_of, plain_letters
from recitara.speechtext.english.capitals import NAMED_BY_LETTER
from recitara.speechtext.rules import vocabulary

_BEFORE = r"(?<![\w'’-])"
_AFTER = r"(?![\w-]|['’]\w)"
_ONE = r"[^\W\d_]"
_RUN = re.compile(
    rf"{_BEFORE}(?:{_ONE}(?:-{_ONE})+|{_ONE}(?:, ?{_ONE})+|{_ONE}(?: {_ONE}){{2,}}|[A-Z] [A-Z])"
    rf"{_AFTER}"
)
_SEVERAL = re.compile(
    rf"{_BEFORE}(?P<letters>PhD|[A-Z]{{1,5}}|[a-z](?=['’]))(?P<ending>['’]?s){_AFTER}(?!\. [a-z\d])"
)
_INITIALS = re.compile(rf"{_BEFORE}(?P<letters>[A-Z]{{2,5}})(?!\w|['’]\w)")
_LONE_A = re.compile(rf"{_BEFORE}A(?:(?=[”’\"')]*(?:[,.;:!?]|$))|(?= to [A-Z]\b))")
_CALLED = re.compile(
    r"\b(?:(?:letters?|capital|small|lower-case|vowel|single) [“‘\"']?(?P<any>[Aa]|[^\W\d_a-zA-Z])"
    r"|(?:an|[Vv]itamin|[Gg]rade|the|[Pp]lan|[Tt]ype|[Rr]ow|[Ss]ection) [“‘\"']?(?P<capital>A)"
    rf"|an [“‘\"']?(?P<small>a)){_AFTER}"
)
"""What tells the letter from the article, and from the French 'à'."""
_LAST_WORD = re.compile(r"([^\W\d_]+)[\s“”‘’\"'(]*$")
_NEAR = 30
"""Characters before a letter in which to look for that word."""
_SPELT = 0.3
"""Share of the sounds that may differ when a whole word is named letter by letter."""

_WITH_VOWELS = NAMED_BY_LETTER | {"AI", "ID", "US"}
"""Initials that are named although they have a vowel. Without one, all are."""
_TITLES = vocabulary("DR FT LT MR MRS MS MT SGT SR JR ST")
_ALSO_WORDS = frozenset("AEIMOSUY")
"""'As', 'Is', 'Us', 'Ms': these need a number or a possessive in front."""
_NUMBERS = vocabulary(
    "two three four five six seven eight nine ten eleven twelve twenty double straight"
)
_OWNERS = vocabulary("the your his her my our their")


@dataclass(frozen=True, slots=True)
class Letters:
    """Letters that stand together in a text."""

    start: int
    end: int
    names: str
    """The letters themselves, small and without accents."""
    ending: str = ""
    """An s, with or without an apostrophe: there are several, or something belongs to them."""
    apart: bool = False
    """Written one by one: 'V, G, V'."""

    @property
    def phones(self) -> Phones:
        """How they sound, each name as a word of its own."""
        sounds: Phones = ()
        for letter in self.names:
            sounds += ((Phone(SPACE),) if sounds else ()) + spelt_out(letter)
        if not self.ending:
            return sounds
        last = sounds[-1].symbol  # Of 'F', 'H', 'L', 'M', 'N', 'S', 'X' or 'Z', else a vowel.
        if last in ("s", "tʃ"):
            return (*sounds, Phone("ɪ"), Phone("z"))
        return (*sounds, Phone("s" if last == "f" else "z"))


def letters_in(text: str) -> tuple[Letters, ...]:
    """Return every place where letters are to be named, in order."""
    found: list[Letters] = []
    for one in (*_runs(text), *_several(text), *_initials(text), *_alone(text)):
        if all(one.end <= other.start or other.end <= one.start for other in found):
            found.append(one)
    return tuple(sorted(found, key=lambda one: one.start))


def _runs(text: str) -> Iterator[Letters]:
    """'S-i-o-b-h-á-n', 'V, G, V', 'A B C', but not the 'I, a' of a sentence, nor 'a-a-a man'."""
    for match in _RUN.finditer(text):
        letters = re.findall(_ONE, match[0])
        plain = plain_letters_of(letters)
        if len(plain) != len(letters) or len(set(plain)) == 1:
            continue
        if len(plain) == 2 and set(plain) <= set("aio"):
            continue
        yield Letters(match.start(), match.end(), plain, apart=True)


def _several(text: str) -> Iterator[Letters]:
    for match in _SEVERAL.finditer(text):
        letters = match["letters"]
        if len(letters) == 1:
            if match["ending"] == "s" and letters in _ALSO_WORDS and not _is_counted(match):
                continue
        elif letters != "PhD" and not _are_named(letters):
            continue
        yield Letters(match.start(), match.end(), letters.lower(), match["ending"])


def _initials(text: str) -> Iterator[Letters]:
    for match in _INITIALS.finditer(text):
        if _are_named(match["letters"]):
            yield Letters(match.start(), match.end(), match["letters"].lower())


def _alone(text: str) -> Iterator[Letters]:
    """'An A in Greek', 'from A to Z', 'the letter á'."""
    for match in _LONE_A.finditer(text):
        yield Letters(match.start(), match.end(), "a")
    for match in _CALLED.finditer(text):
        start, end = match.span(match.lastgroup or 0)
        if plain := plain_letters_of([text[start:end]]):
            yield Letters(start, end, plain)


def plain_letters_of(letters: list[str]) -> str:
    """Return single letters without their accents: nobody says "a acute" when spelling a name."""
    return "".join(plain_letters(letter)[:1] for letter in letters)


def _is_counted(match: re.Match[str]) -> bool:
    """Whether 'As' comes after a number, or belongs to somebody in the middle of a sentence."""
    before = _LAST_WORD.search(match.string[max(0, match.start() - _NEAR) : match.start()])
    if before is None:
        return False
    word = before[1].lower()
    return word in _NUMBERS or (word in _OWNERS and before[1].islower())


def _are_named(capitals: str) -> bool:
    if capitals in _TITLES:
        return False
    return capitals in _WITH_VOWELS or not re.search("[AEIOUY]", capitals)


def names_letters(word: str, said: Phones) -> bool:
    """Whether a voice that says ``word`` as ``said`` names its letters, or the first ones.

    "Kay-vasir" for Kvasir and "tee-tchaikovsky" are as wrong as "pee eff eff tee": they happen
    where a spelling begins as no English word does.
    """
    letters = plain_letters(word)
    if len(letters) < 2 or not said:
        return False
    if distance(said, spelt_out(letters), mind_stress=False) < _SPELT * len(said):
        return True
    if set(letters[:2]) & set("aeiouy"):
        return False
    plain = [phone.symbol for phone in said if phone.symbol != SPACE]
    name = [phone.symbol for phone in spelt_out(letters[0])]
    if plain[: len(name)] != name:
        return False
    if spelt_out(letters[0])[0].is_vowel:  # 'Em': no word that is written with M begins so.
        return True
    after = plain[len(name) :]
    sounds = {spelt_out(letters[1])[0].symbol, *consonants_of(letters[1:])[:1]}
    return bool(after) and after[0] in sounds
