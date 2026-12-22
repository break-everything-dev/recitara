"""Works out whose voice it is: gender, age and accent."""

import re
from collections.abc import Iterator
from typing import TypeVar

from recitara.casting import clues
from recitara.casting.profile import Profile, Statement
from recitara.domain.cast import CharacterRole
from recitara.domain.evidence import Attributed, Basis, Evidence
from recitara.domain.voice import Gender

T = TypeVar("T")

_NARRATOR_AGE = 42
_RELATIONS = re.compile(r"relat|famil|kin", re.IGNORECASE)
_NAMED_BY_AGE = (
    (r"grand(?:mother|father|ma|pa|mamma|papa)|granny", 72, 0.7),
    (r"old", 71, 0.6),
    (r"little|tiny|baby", 9, 0.55),
    (r"young", 22, 0.55),
)
_UP_TO_NINETEEN = (
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen"
)
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety"
_VALUES = {
    **{word: value for value, word in enumerate(_UP_TO_NINETEEN.split(), 1)},
    **{word: 10 * value for value, word in enumerate(_TENS.split(), 2)},
}
_NUMBER = re.compile(
    rf"\b(?:(?P<tens>{'|'.join(_TENS.split())})(?:[\s-](?P<ones>{'|'.join(_UP_TO_NINETEEN.split()[:9])}))?"
    rf"|(?P<small>{'|'.join(_UP_TO_NINETEEN.split())})|(?P<decade>\w+)ties)\b",
    re.IGNORECASE,
)


def inferred(
    value: T, confidence: float, reason: str, evidence: tuple[Evidence, ...] = ()
) -> Attributed[T]:
    """Return a value we worked out, with what a reviewer needs in order to disagree."""
    return Attributed(
        value=value,
        basis=Basis.INFERRED,
        confidence=round(confidence, 2),
        reason=reason,
        evidence=evidence,
    )


def infer_gender(profile: Profile) -> Attributed[Gender]:
    """Weigh titles, kinship, first names and pronouns."""
    if profile.role is CharacterRole.GROUP:
        return inferred(Gender.NEUTRAL, 0.6, "Several people speak together.")
    votes = {gender: list(_votes_for(gender, profile)) for gender in (Gender.FEMALE, Gender.MALE)}
    totals = {gender: sum(weight for weight, _ in found) for gender, found in votes.items()}
    margin = abs(totals[Gender.FEMALE] - totals[Gender.MALE])
    if margin:
        winner = max(totals, key=lambda gender: totals[gender])
        clue = max(votes[winner], key=lambda vote: vote[0])[1]
        return inferred(winner, min(0.9, 0.5 + 0.13 * margin), f"Inferred from {clue}.")
    if profile.role is CharacterRole.NARRATOR:
        why = "The book does not say who tells it. Left open: the best reading voice gets the part."
    else:
        why = "The book does not say. Left open: whichever voice stands out best gets the part."
    return inferred(Gender.NEUTRAL, 0.2, why)


def _votes_for(gender: Gender, profile: Profile) -> Iterator[tuple[float, str]]:
    words = clues.GENDER_WORDS[gender]
    for statement, found in profile.search(words, identity=True, names=True):
        weight = 3 if statement is profile.names else 2
        yield weight, statement.quote(found)
    first_names = [name.split() for name in profile.names.text.lower().split(", ")]
    if any(part in clues.FIRST_NAMES[gender] for name in first_names for part in name[:2]):
        yield 2, f"the name {profile.names.text.split(', ')[0]}"
    pronouns = clues.GENDER_PRONOUNS[gender]
    pattern = re.compile(rf"\b(?:{pronouns})\b", re.IGNORECASE)
    if count := sum(len(pattern.findall(s.text)) for s in profile.statements):
        yield min(2.0, 0.5 * count), f"‘{pronouns.split('|')[0]}’ in the description"


def infer_age(profile: Profile, spread: float) -> Attributed[int]:
    """Look for a number, then for words such as 'elderly', then for titles.

    ``spread``, from -1 to 1, keeps people of unknown age from all being equally old.
    """
    for statement in profile.statements:
        if (years := _stated_age(statement)) is not None:
            reason = f"Inferred from ‘{statement.text[:80]}’ ({statement.origin})."
            return inferred(years, 0.9, reason, statement.evidence)
    for identity in (True, False):
        for statement in sorted(profile.statements, key=lambda s: "age" not in s.origin):
            if not identity and _RELATIONS.search(statement.origin):
                continue  # 'friend of the old Duke' says nothing about the friend.
            if guess := _first_age(statement, clues.AGES, identity=identity):
                return guess
    for table in (_NAMED_BY_AGE, clues.AGES, clues.AGES_BY_TITLE):
        if guess := _first_age(profile.names, table, identity=False):
            return guess
    if profile.role is CharacterRole.NARRATOR:
        return inferred(_NARRATOR_AGE, 0.4, "An experienced reader suits most books.")
    return inferred(
        round(38 + 12 * spread), 0.2, "The book gives no hint; an adult of no particular age."
    )


def _stated_age(statement: Statement) -> int | None:
    """Return the age if there is a number for it, in digits or in words."""
    text = _in_digits(statement.text)
    if "age" in statement.origin and (bare := re.search(r"\b\d{1,2}\b", text)):
        return int(bare[0])
    for found in clues.EXPLICIT_AGE.finditer(text):
        if found["whose"] and found.start() > statement.identity_ends:
            continue  # 'Mother of Virginia, a girl of fifteen.'
        if found["decade"]:
            return int(found["decade"]) + 5
        return int(found["years"] or found["old"] or found["of"])
    return None


def _first_age(
    statement: Statement, table: tuple[tuple[str, int, float], ...], *, identity: bool
) -> Attributed[int] | None:
    """Return the age for the earliest word: a 'wife of the old Duke' is a wife."""
    matches = []
    for order, (words, age, confidence) in enumerate(table):
        pattern = re.compile(rf"\b(?:{words})\b", re.IGNORECASE)
        if found := statement.find(pattern, identity=identity):
            matches.append((found.start(), order, age, confidence, found))
    if not matches:
        return None
    _, _, age, confidence, found = min(matches, key=lambda match: match[:2])
    return inferred(
        age,
        confidence if identity else confidence - 0.1,
        f"Inferred from {statement.quote(found)}.",
        statement.evidence,
    )


def infer_accent(profile: Profile, unknown: Attributed[str]) -> Attributed[str]:
    """Return an accent if the book hints at one, else ``unknown`` with a remark."""
    for words, tag in clues.ACCENTS:
        for statement, found in profile.search(words, identity=True, names=True):
            confidence = 0.75 if statement.about_voice else 0.55
            reason = f"Inferred from {statement.quote(found)}."
            return inferred(tag, confidence, reason, statement.evidence)
    return unknown.model_copy(
        update={"reason": "The book gives no hint, so the engine's usual accent is used."}
    )


def _in_digits(text: str) -> str:
    """Return 'a girl of fifteen' as 'a girl of 15', 'his fifties' as 'his 50s'."""

    def digits(match: re.Match[str]) -> str:
        if match["decade"]:
            value = _VALUES.get(match["decade"].lower() + "ty")
            return f"{value}s" if value else match[0]
        words = (match["tens"], match["ones"], match["small"])
        return str(sum(_VALUES[word.lower()] for word in words if word))

    return _NUMBER.sub(digits, text)
