"""Finds the people of a book by the names that speech tags and titles give away."""

import re
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence

from recitara.analysis.names import (
    SPOUSE_TITLE,
    clearly_different,
    gender_of_name,
    introduces_somebody,
    is_generic,
    is_plural,
    most_complete,
    parse_name,
    same_name,
    slug,
    with_surname_of,
)
from recitara.analysis.rules.directory import Directory, Person
from recitara.analysis.segmentation import Piece
from recitara.analysis.tags import PRONOUNS, tag_after, tag_before
from recitara.domain.book import Book
from recitara.domain.script import SegmentKind
from recitara.domain.voice import Gender

_NAME_WORD = r"[A-Z](?:['’][A-Z])?[\w-]+"
_TITLED = re.compile(
    r"\b(?:(?:Mrs?|Ms|Dr|Rev)\.?|Miss|Sir|Lord|Lady|Captain|Colonel|Professor|Madame|Monsieur|"
    rf"Uncle|Aunt|Father|Mother|Inspector)\s+(?:[A-Z]\.\s+)*{_NAME_WORD}"
    rf"(?:\s+(?:[A-Z]\.\s+|de\s+|von\s+)?{_NAME_WORD})?"
)
_APPOSITION = re.compile(
    r",\s+(?P<what>the\s+(?:[\w-]+\s+){0,3}?[\w-]+),(?!\s+(?:and|or|the|an?)\b)"
)
"""Not in a list: "the King, the Queen, and Alice" are three people."""
_PRONOUN = re.compile(r"\b(?:(he|his|him|himself)|(she|her|hers|herself))\b", re.IGNORECASE)
_OTHER_SIDE = {
    **dict.fromkeys(["uncle", "aunt"], ("nephew", "niece")),
    **dict.fromkeys(["grandfather", "grandmother"], ("grandson", "granddaughter")),
    **dict.fromkeys(["master", "mistress"], ("servant", "maid", "valet", "butler")),
}
"""If there is "Scrooge's nephew", then "the uncle" is Scrooge."""
_VOTING_REACH = 90
"""Characters after a name in which a pronoun is taken to mean that person."""


def find_people(book: Book, pieces: Mapping[int, Sequence[Piece]]) -> Directory:
    """Collect everybody who is said to speak, and everybody with a title."""
    names: Counter[str] = Counter()
    doubtful: list[str] = []
    for chapter in book.chapters:
        for piece in pieces[chapter.index]:
            if piece.kind is not SegmentKind.NARRATION:
                continue
            text = chapter.text[piece.start : piece.end]
            names.update(_tidy(match.group()) for match in _TITLED.finditer(text))
            for tag in (tag_after(text), tag_before(text)):
                if not tag or tag.subject.lower() in PRONOUNS:
                    continue
                name = _tidy(tag.subject)
                is_proper = parse_name(name).is_proper
                if is_proper or introduces_somebody(name, speaks=tag.is_direct):
                    names[name] += 1
                else:
                    doubtful.append(name)
    # "The kettle sighed, and said": a person only if it is said to speak elsewhere.
    speaking = {parse_name(name).noun for name in names}
    names.update(name for name in doubtful if parse_name(name).noun in speaking)
    text = "\n".join(chapter.text for chapter in book.chapters)
    names = Counter({name: count for name, count in names.items() if _is_a_name(name, text)})
    names = _without_epithets(names)
    groups = _join_descriptions(_group(names), text)
    taken: set[str] = set()
    people: list[Person] = []
    for group in groups:
        shown = most_complete(group)
        person_id = slug(shown, taken)
        taken.add(person_id)
        others = sorted({n for n in group if n != shown})
        gender = next((g for n in (shown, *others) if (g := gender_of_name(n))), None)
        people.append(Person(person_id, [shown, *others], gender, is_plural(shown)))
    directory = Directory(people)
    _vote_on_gender(directory, text)
    return directory


def _tidy(name: str) -> str:
    name = " ".join(name.split()).removesuffix("'s").removesuffix("’s")
    return re.sub(r"(?i)^one of\s+", "", name)


def _is_a_name(subject: str, text: str) -> bool:
    if is_generic(subject) or not (parsed := parse_name(subject)).words:
        return False
    # "Horrible animals" begins a sentence; the word has no capital anywhere else.
    is_common_word = " " not in subject and re.search(rf"\b{re.escape(subject.lower())}\b", text)
    return not (parsed.is_proper and is_common_word)


def _without_epithets(names: Counter[str]) -> Counter[str]:
    """Count "the astonished Dorothy" as "Dorothy", if that is a name of its own here."""
    result: Counter[str] = Counter()
    for name, count in names.items():
        last = name.split()[-1]
        has_epithet = not parse_name(name).is_proper and last[:1].isupper()
        result[last if has_epithet and last in names else name] += count
    return result


def _group(names: Counter[str]) -> list[list[str]]:
    """Put names that must be the same person together, the fullest names first."""
    groups: list[list[str]] = []

    def fullest_first(name: str) -> tuple[int, bool, int, str]:
        parsed = parse_name(name)
        return -len(parsed.words), not parsed.title, -names[name], name

    for name in sorted(names, key=fullest_first):
        fitting = [
            group
            for group in groups
            if any(same_name(name, other) for other in group)
            and not any(clearly_different(name, other) for other in group)
        ]
        if len(fitting) > 1:  # plain "Bingley" is Mr. Bingley, not his sister
            fitting = [g for g in fitting if any(parse_name(n).title == "mr" for n in g)]
        if len(fitting) == 1:
            fitting[0].append(name)
        else:
            groups.append([name])
    return groups


def _join_descriptions(groups: list[list[str]], text: str) -> list[list[str]]:
    """Use "Mrs. Umney, the housekeeper," to find out who "the old housekeeper" is.

    "Scrooge's nephew" tells who "the uncle" is in the same way.
    """
    owners: defaultdict[str, set[int]] = defaultdict(set)
    for match in _APPOSITION.finditer(text):
        noun = parse_name(match["what"]).noun
        before = " ".join(text[max(0, match.start() - 60) : match.start()].split())
        for number, group in enumerate(groups):
            if any(before.endswith(name) for name in group):
                owners[noun].add(number)
    relations = [parse_name(name) for group in groups for name in group]
    for noun, others in _OTHER_SIDE.items():
        for relation in relations:
            if relation.owner and relation.noun in others:
                owners[noun].update(
                    number
                    for number, group in enumerate(groups)
                    if any(
                        name == relation.owner or same_name(name, relation.owner) for name in group
                    )
                )
    for number, group in enumerate(groups):  # "Mr. Bennet's wife"
        for relation in map(parse_name, group):
            title = SPOUSE_TITLE.get(relation.noun)
            spouse = with_surname_of(title, relation.owner) if title and relation.owner else ""
            owners[relation.noun].update(
                n
                for n, g in enumerate(groups)
                if n != number and any(same_name(spouse, o) for o in g)
            )
    joined: list[list[str]] = [list(group) for group in groups]
    for number, group in enumerate(groups):
        described = parse_name(group[0])
        owner = owners.get(described.noun, set()) - {number}
        if described.is_proper or len(owner) != 1:
            continue
        target = joined[owner.pop()]
        genders = {gender_of_name(name) for name in (*target, *group)} - {None}
        if target and len(genders) < 2:
            target += group
            joined[number] = []
    return [group for group in joined if group]


def _vote_on_gender(directory: Directory, text: str) -> None:
    """Let the pronouns that follow a name decide where the name itself says nothing."""
    votes: defaultdict[str, Counter[Gender]] = defaultdict(Counter)
    mentions = directory.mentions(text)
    next_starts = [start for start, _, _ in mentions[1:]] + [len(text)]
    for (_, end, person), next_start in zip(mentions, next_starts, strict=False):
        limit = min(end + _VOTING_REACH, next_start)
        if pronoun := _PRONOUN.search(text, end, limit):
            votes[person.id][Gender.MALE if pronoun.group(1) else Gender.FEMALE] += 1
    for person in directory.people:
        if person.gender is None and not person.is_group and votes[person.id]:
            person.gender = votes[person.id].most_common(1)[0][0]
