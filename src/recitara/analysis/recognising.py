"""Who in the book is somebody the cast already knows.

The book is read as if there were no cast yet. That way the questions to the model depend on
the book alone, and reading it again costs nothing, whatever casting or the user has done to
the cast in the meantime. Only afterwards are the people of the reading matched with the
people of the cast, by the rules below.
"""

from collections.abc import Mapping, Sequence

from recitara.analysis.names import is_generic, same_name, slug
from recitara.domain.cast import NARRATOR_ID, Cast, Character, CharacterRole
from recitara.domain.script import ChapterScript
from recitara.domain.voice import Gender


def is_first_reading(known: Sequence[Character]) -> bool:
    """Whether the cast, if there is one, was brought along from another book."""
    return not any(character.line_count for character in known)


def recognise(
    found: Sequence[Character],
    known: Sequence[Character],
    told: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Map ids given while reading to the ids the same people have in the cast.

    ``told`` holds what is settled already. Several people of the reading may be one person
    of the cast: the user has joined them. But that takes the exact name; a similar name is
    enough only for somebody nobody else lays claim to.
    """
    first = is_first_reading(known)
    ids = dict(told or {})
    strangers = [c for c in found if c.id not in ids and c.id != NARRATOR_ID]
    for person in strangers:
        # "The old man" of the last book is not the old man of this one.
        if first and is_generic(person.name):
            continue
        same = [k for k in known if _is_exactly(person, k, first=first)]
        if same:
            ids[person.id] = max(same, key=lambda k: (k.line_count > 0, k.id == person.id)).id
    claimed = set(ids.values())
    for person in strangers:
        if person.id in ids or is_generic(person.name):
            continue
        similar = [
            k
            for k in known
            if k.id not in claimed
            and _could_be(person, k)
            and any(same_name(person.name, name) for name in (k.name, *k.aliases))
        ]
        if len(similar) == 1:
            ids[person.id] = similar[0].id
            claimed.add(similar[0].id)
    return ids


def with_known_ids(
    cast: Cast, scripts: Sequence[ChapterScript], known: Sequence[Character], ids: Mapping[str, str]
) -> tuple[Cast, tuple[ChapterScript, ...]]:
    """Give everybody the id they have in the cast, and newcomers one that is free."""
    taken = {character.id for character in known} | {NARRATOR_ID}
    final: dict[str, str] = dict(ids)
    for character in cast.characters:
        if character.id not in final and character.id != NARRATOR_ID:
            final[character.id] = (
                slug(character.name, taken) if character.id in taken else character.id
            )
            taken.add(final[character.id])
    renamed = tuple(
        script.model_copy(
            update={
                "segments": tuple(
                    s.model_copy(update={"speaker": final[s.speaker]}) if s.speaker in final else s
                    for s in script.segments
                )
            }
        )
        for script in scripts
    )
    characters = tuple(c.model_copy(update={"id": final.get(c.id, c.id)}) for c in cast.characters)
    teller = cast.narrator_is and final.get(cast.narrator_is, cast.narrator_is)
    return cast.model_copy(update={"characters": characters, "narrator_is": teller}), renamed


def _is_exactly(person: Character, known: Character, *, first: bool) -> bool:
    # Within one book an id is proof enough: the user may have changed name and gender.
    if person.id == known.id and not first:
        return True
    name = _plain(person.name)
    return _could_be(person, known) and any(
        name == _plain(other) for other in (known.name, *known.aliases)
    )


def _could_be(one: Character, other: Character) -> bool:
    if (one.role is CharacterRole.GROUP) != (other.role is CharacterRole.GROUP):
        return False
    genders = {one.design.gender.value, other.design.gender.value} - {Gender.NEUTRAL}
    return len(genders) < 2


def _plain(name: str) -> str:
    return " ".join(name.lower().split()).removeprefix("the ")
