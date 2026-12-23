"""Hands the voices of an earlier book to the next one in the series."""

from typing import TypeVar

from recitara.casting.matching import Matches
from recitara.contract.casts import MergeAction, MergeEntry, MergeReport
from recitara.domain.cast import Cast, Character, SeriesWord, Trait, VoicePhase
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.voice import EngineVoice, VoiceDesign

T = TypeVar("T")

_VOICE_BREAKS = 14
"""Around this age a voice changes so much that the old one no longer fits."""
_MORE_THAN_A_GUESS = 0.5


def merge_cast(current: Cast, imported: Cast) -> tuple[Cast, MergeReport]:
    """Bring the voices of an earlier book into this one.

    Characters are matched by id, name and alias. A match takes over the imported voice
    unless ``reuse_voice`` is off, in which case only the identity carries over.

    Characters who do not appear in this book are not added: they would compete for voices
    without ever speaking. They stay in the earlier book's cast file, and any number of
    casts can be merged one after another. Only an empty cast, before this book has been
    read, takes everybody, so that the analysis knows whom to expect. Who tells the story is
    never taken over: Watson does not narrate every book he appears in.
    """
    if not current.characters:
        return _adopt_everyone(current, imported)
    matches = Matches(current, imported)
    characters, entries = [], []
    for character in current.characters:
        earlier = matches.found.get(character.id)
        if earlier is None:
            merged, entry = character, _new_here(character, matches)
        else:
            merged, entry = _carry_over(character, earlier, imported.title)
        characters.append(merged)
        entries.append(entry)
    characters, entries = _separate_doubles(characters, entries)
    matched = {earlier.id for earlier in matches.found.values()}
    absent = [
        MergeEntry(
            character_id=character.id,
            name=character.name,
            action=MergeAction.KEPT,
            note="Does not appear in this book. Not added here; the earlier cast file keeps them.",
        )
        for character in imported.characters
        if character.id not in matched
    ]
    cast = current.model_copy(
        update={
            "characters": tuple(characters),
            "series": current.series or imported.series,
            "words": _joined_words(current, imported),
        }
    )
    return cast, MergeReport(entries=(*entries, *absent))


def _joined_words(current: Cast, imported: Cast) -> tuple[SeriesWord, ...]:
    """Take over how words are said, except those that came with an earlier import."""
    known = {word.written for word in current.words}
    return (*current.words, *(word for word in imported.words if word.written not in known))


def _adopt_everyone(current: Cast, imported: Cast) -> tuple[Cast, MergeReport]:
    characters = tuple(_as_newcomer(c, imported.title) for c in imported.characters)
    entries = tuple(
        MergeEntry(
            character_id=character.id,
            name=character.name,
            action=MergeAction.REUSED if character.voices else MergeAction.NEW_VOICE,
            matched_with=character.name,
            note="Taken over before this book was read.",
        )
        for character in characters
    )
    cast = current.model_copy(
        update={
            "characters": characters,
            "series": current.series or imported.series,
            "words": _joined_words(current, imported),
        }
    )
    return cast, MergeReport(entries=entries)


def _as_newcomer(character: Character, title: str) -> Character:
    """Return a character with everything that belongs to the earlier book removed."""
    reusable = character.reuse_voice
    voices, design, _ = _voices_at(character, None)
    return character.model_copy(
        update={
            "voices": voices if reusable else {},
            "design": _from_earlier_book(design, title),
            "traits": tuple(_earlier_trait(trait, title) for trait in character.traits),
            "phases": (),
            "line_count": 0,
            "voice_locked": character.voice_locked and reusable,
        }
    )


def _new_here(character: Character, matches: Matches) -> MergeEntry:
    note = ""
    if names := matches.doubtful.get(character.id):
        note = f"Could be {' or '.join(names)} in the earlier book, so nothing was assumed."
    return MergeEntry(
        character_id=character.id, name=character.name, action=MergeAction.ADDED, note=note
    )


def _carry_over(here: Character, earlier: Character, title: str) -> tuple[Character, MergeEntry]:
    """Combine two entries for one person. What this book says takes precedence."""
    known = {trait.attribute.lower() for trait in here.traits}
    identity = {
        "aliases": _aliases(here, earlier),
        "summary": here.summary or earlier.summary,
        "traits": (
            *here.traits,
            *(_earlier_trait(t, title) for t in earlier.traits if t.attribute.lower() not in known),
        ),
        "reuse_voice": here.reuse_voice and earlier.reuse_voice,
    }
    now = _known_age(here.design)
    voices, design, when = _voices_at(earlier, now)
    then = _known_age(design)

    action, note = MergeAction.NEW_VOICE, ""
    if here.voice_locked:
        action, note = MergeAction.KEPT, "You chose this voice yourself, so it stays."
    elif not earlier.reuse_voice:
        note = "Set not to reuse the voice."
        identity |= {"voices": _unlike(here.voices, earlier)}
    elif now is not None and then is not None and _sounds_another_age(then, now):
        note = (
            f"About {then} years old in the earlier book and about {now} here, so the old "
            "voice was not reused. Accent and timbre were kept."
        )
        identity |= {
            "voices": _unlike(here.voices, earlier),
            "design": _related(here.design, design, title),
        }
    else:
        action = MergeAction.REUSED
        note = when or ("" if voices else "Had no voice yet; the description was taken over.")
        identity |= {
            "voices": {**here.voices, **voices},
            "phases": tuple(_with_inherited(phase, voices, design) for phase in here.phases),
            "design": _preferring_user(here.design, _from_earlier_book(design, title)),
            "voice_locked": earlier.voice_locked,
        }
    entry = MergeEntry(
        character_id=here.id,
        name=here.name,
        action=action,
        matched_with=earlier.name,
        note=note,
    )
    return here.model_copy(update=identity), entry


def _with_inherited(
    phase: VoicePhase, inherited: dict[str, EngineVoice], earlier: VoiceDesign
) -> VoicePhase:
    """Let a returning voice be heard in the stages of life it fits, too.

    In other stages the voice cast for this book goes, so that a new one is made that is
    related to the inherited voice.
    """
    theirs, now = _known_age(earlier), _known_age(phase.design)
    fits = theirs is None or now is None or not _sounds_another_age(theirs, now)
    own = {engine: voice for engine, voice in phase.voices.items() if engine not in inherited}
    return phase.model_copy(update={"voices": {**own, **(inherited if fits else {})}})


def _voices_at(
    character: Character, age: int | None
) -> tuple[dict[str, EngineVoice], VoiceDesign, str]:
    """Return how ``character`` sounded in the earlier book at the age closest to ``age``.

    If the age in this book is unknown, the last phase counts, because that is how the
    listener remembers them.
    """
    if not character.phases:
        return character.voices, character.design, ""
    phases = sorted(character.phases, key=lambda phase: (phase.chapter, phase.paragraph))
    if age is None:
        chosen = phases[-1]
    else:
        chosen = min(reversed(phases), key=lambda phase: abs(phase.design.age.value - age))
        if abs(character.design.age.value - age) < abs(chosen.design.age.value - age):
            return character.voices, character.design, ""
    return chosen.voices or character.voices, chosen.design, f"As in the phase “{chosen.label}”."


def _known_age(design: VoiceDesign) -> int | None:
    """Return the age unless it was little more than a guess, such as 24 for any 'Miss'."""
    age = design.age
    guessed = age.basis is Basis.DEFAULT or (
        age.basis is Basis.INFERRED and age.confidence < _MORE_THAN_A_GUESS
    )
    return None if guessed else age.value


def _sounds_another_age(then: int, now: int) -> bool:
    """5 and 50, or 12 and 17, but not 30 and 40."""
    younger, older = sorted((then, now))
    if younger < _VOICE_BREAKS:
        return older - younger >= 4
    return older - younger >= max(12, 0.4 * younger)


def _related(here: VoiceDesign, earlier: VoiceDesign, title: str) -> VoiceDesign:
    """Keep what stays with a person for life, where this book does not say otherwise."""
    lasting = _from_earlier_book(earlier, title)
    update = {
        name: getattr(lasting, name)
        for name in ("gender", "accent", "timbre")
        if getattr(here, name).basis in (Basis.DEFAULT, Basis.INFERRED)
        and getattr(lasting, name).basis is not Basis.DEFAULT
    }
    return here.model_copy(update=update)


def _preferring_user(here: VoiceDesign, earlier: VoiceDesign) -> VoiceDesign:
    """Take the earlier design, except where the user has decided something for this book."""
    decided = {
        name: getattr(here, name) for name in _ATTRIBUTES if getattr(here, name).basis is Basis.USER
    }
    return earlier.model_copy(update=decided)


_ATTRIBUTES = ("gender", "age", "pitch", "pace", "energy", "timbre", "accent")


def _from_earlier_book(design: VoiceDesign, title: str) -> VoiceDesign:
    return design.model_copy(
        update={name: _second_hand(getattr(design, name), title) for name in _ATTRIBUTES}
    )


def _earlier_trait(trait: Trait, title: str) -> Trait:
    return trait.model_copy(update={"detail": _second_hand(trait.detail, title)})


def _second_hand(attribute: Attributed[T], title: str) -> Attributed[T]:
    """Return a value whose evidence is in another book.

    The quotation cannot be looked up in this one, so it moves into the reason and the
    value no longer counts as documented here.
    """
    if attribute.basis is not Basis.DOCUMENTED:
        return attribute.model_copy(update={"evidence": ()})
    book = f"“{title}”" if title else "the earlier book"
    quote = f": ‘{attribute.evidence[0].quote}’" if attribute.evidence else ""
    return attribute.model_copy(
        update={"basis": Basis.INFERRED, "reason": f"Documented in {book}{quote}", "evidence": ()}
    )


def _aliases(here: Character, earlier: Character) -> tuple[str, ...]:
    names = dict.fromkeys((*here.aliases, earlier.name, *earlier.aliases))
    return tuple(name for name in names if name != here.name)


def _unlike(voices: dict[str, EngineVoice], earlier: Character) -> dict[str, EngineVoice]:
    """Drop voices that are the very ones the character should no longer use."""
    return {
        engine: voice for engine, voice in voices.items() if voice != earlier.voices.get(engine)
    }


def _separate_doubles(
    characters: list[Character], entries: list[MergeEntry]
) -> tuple[list[Character], list[MergeEntry]]:
    """Take away a voice cast for this book if somebody has just inherited the same one."""
    inherited = [
        (engine, voice.params)
        for character, entry in zip(characters, entries, strict=True)
        if entry.action is MergeAction.REUSED
        for engine, voice in character.voices.items()
    ]
    for index, (character, entry) in enumerate(zip(characters, entries, strict=True)):
        if entry.action is MergeAction.REUSED or character.voice_locked:
            continue
        voices = {
            engine: voice
            for engine, voice in character.voices.items()
            if (engine, voice.params) not in inherited
        }
        if len(voices) < len(character.voices):
            characters[index] = character.model_copy(update={"voices": voices})
            note = f"{entry.note} Needs another voice, because a returning character has theirs."
            entries[index] = entry.model_copy(update={"note": note.strip()})
    return characters, entries
