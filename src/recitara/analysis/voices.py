"""Pass 1, last part: from what was noted about somebody to how they sound."""

from collections.abc import Sequence
from typing import TypeVar

from recitara.analysis.answers import (
    Claim,
    Sex,
    StageNote,
    Topic,
    ValueNote,
    VoiceNote,
    VoiceNotes,
    Weight,
)
from recitara.analysis.names import gender_of_name, slug
from recitara.analysis.passages import BookIndex, Budget, estimate_tokens, in_chunks, share_context
from recitara.analysis.people import STAGE, Entry, Sighting
from recitara.analysis.questions import Questions, in_parts, load_prompt
from recitara.domain.cast import Character, CharacterRole, Trait, VoicePhase
from recitara.domain.evidence import Attributed, Basis, Evidence
from recitara.domain.voice import Gender, VoiceDesign
from recitara.ports import Progress, UnusableAnswerError

T = TypeVar("T")

_MOST_TEXT = 12_000
_MOST_ANSWER = 14_000
_ANSWER_TOKENS_PER_PERSON = 700
_MOST_SIGHTINGS = 24
_MOST_TRAITS = 12
_CONFIDENCE = {Basis.DOCUMENTED: 0.9, Basis.INFERRED: 0.6}
_FIRST = (Topic.VOICE, Topic.AGE, Topic.LIFE_STAGE, Topic.ACCENT, Topic.MANNER)
"""What matters most for a voice, in this order."""
_TRAIT_NAMES = {
    Topic.VOICE: "voice",
    Topic.ACCENT: "accent",
    Topic.MANNER: "manner",
    Topic.ROLE: "role",
    Topic.RELATIONSHIP: "relationship",
    Topic.AGE: "age",
    Topic.LIFE_STAGE: "life stage",
}
_ROLES = {
    Weight.MAIN: CharacterRole.MAIN,
    Weight.SUPPORTING: CharacterRole.SUPPORTING,
    Weight.MINOR: CharacterRole.MINOR,
}


def describe_voices(
    title: str,
    language: str,
    entries: Sequence[Entry],
    index: BookIndex,
    questions: Questions,
    progress: Progress,
) -> list[Character]:
    """Turn every entry into a character with as much of a voice as the book supports."""
    taken: set[str] = {entry.known_id for entry in entries if entry.known_id}
    people: list[tuple[str, Entry]] = []
    for entry in entries:
        person_id = entry.known_id or slug(entry.name, taken)
        taken.add(person_id)
        people.append((person_id, entry))
    budget = share_context(
        questions.context_tokens,
        load_prompt("voices").system.template,
        most_text=_MOST_TEXT,
        most_answer=_MOST_ANSWER,
    )

    notes: dict[str, VoiceNote] = {}

    def ask(some: list[tuple[str, Entry]]) -> list[VoiceNote]:
        return questions.ask(
            "voices",
            VoiceNotes,
            max_output_tokens=budget.answer_tokens,
            title=title,
            language=language,
            characters="\n\n".join(_sheet(person_id, entry) for person_id, entry in some),
            count=str(len(some)),
        ).voices

    def give_up(some: list[tuple[str, Entry]], error: UnusableAnswerError) -> list[VoiceNote]:
        names = ", ".join(entry.name for _, entry in some)
        progress.update(STAGE, len(notes), len(people), f"No voice notes for {names}: {error}")
        return []

    for batch in _batches(people, budget):
        progress.update(STAGE, len(notes), len(people), "Describing voices")
        for answer in in_parts(batch, ask, give_up):
            notes.update({note.id: note for note in answer})
    progress.update(STAGE, len(people), len(people), "Describing voices")
    return [
        _character(person_id, entry, notes.get(person_id), index) for person_id, entry in people
    ]


def _batches(people: list[tuple[str, Entry]], budget: Budget) -> list[list[tuple[str, Entry]]]:
    size = budget.text_tokens
    share = max(1, size * _ANSWER_TOKENS_PER_PERSON // budget.answer_tokens)
    return list(in_chunks(people, lambda p: max(share, estimate_tokens(_sheet(*p))), size))


def _sheet(person_id: str, entry: Entry) -> str:
    """What the casting director gets to read about one person."""
    kind = "group" if entry.is_group else (entry.gender.value if entry.gender else "unknown")
    lines = [f"### {person_id}", f"{'; '.join(entry.names[:8])} | {kind}"]
    for seen in _most_useful(entry.sightings):
        quote = f' "{seen.evidence.quote}"' if seen.evidence else ""
        lines.append(f"{seen.number}. [{seen.paragraph}] {seen.about.value}: {seen.learnt}{quote}")
    return "\n".join(lines)


def _most_useful(sightings: Sequence[Sighting]) -> list[Sighting]:
    if len(sightings) <= _MOST_SIGHTINGS:
        return list(sightings)

    def rank(seen: Sighting) -> tuple[bool, int]:
        return seen.evidence is None, _FIRST.index(seen.about) if seen.about in _FIRST else 9

    kept = sorted(sightings, key=rank)[:_MOST_SIGHTINGS]
    return sorted(kept, key=lambda seen: seen.number)


# --- From notes to a character ---------------------------------------------------------------


def _character(person_id: str, entry: Entry, note: VoiceNote | None, index: BookIndex) -> Character:
    by_number = {seen.number: seen for seen in entry.sightings}
    note = note or VoiceNote(id=person_id, weight=entry.weight)
    design = _design(entry, note, by_number)
    return Character(
        id=person_id,
        name=entry.name[:1].upper() + entry.name[1:],
        aliases=tuple(entry.names[1:]),
        role=CharacterRole.GROUP if entry.is_group else _ROLES[note.weight],
        summary=note.summary,
        traits=_traits(entry.sightings),
        design=design,
        phases=_phases(note.stages, design, by_number, index),
    )


def _design(entry: Entry, note: VoiceNote, seen: dict[int, Sighting]) -> VoiceDesign:
    default = VoiceDesign()
    timbre = tuple(dict.fromkeys(note.timbre.value))[:3]
    return VoiceDesign(
        gender=_gender(entry, note, seen),
        age=_attributed(note.age, _age(note.age.value), default.age, seen),
        pitch=_attributed(note.pitch, _within(note.pitch.value, -1, 1), default.pitch, seen),
        pace=_attributed(note.pace, _within(note.pace.value, 0.7, 1.4), default.pace, seen),
        energy=_attributed(note.energy, _within(note.energy.value, 0, 1), default.energy, seen),
        timbre=_attributed(note.timbre, timbre, default.timbre, seen) if timbre else default.timbre,
        accent=_attributed(note.accent, note.accent.value, default.accent, seen)
        if note.accent.value
        else default.accent,
        description=note.description,
    )


def _attributed(
    note: ValueNote, value: T | None, default: Attributed[T], seen: dict[int, Sighting]
) -> Attributed[T]:
    """Attach what was found in the text. Without a find, nothing counts as documented."""
    if note.basis is Claim.UNKNOWN or value is None:
        return default
    evidence = _evidence(note.observations, seen)
    reason = note.reason
    if note.basis is Claim.DOCUMENTED and evidence:
        basis = Basis.DOCUMENTED
    else:
        basis = Basis.INFERRED
        if note.basis is Claim.DOCUMENTED:
            reason = f"{reason} (Said to be in the book, but no quotation was found.)".lstrip()
        reason = reason or "Concluded from the story as a whole."
    return Attributed(
        value=value,
        basis=basis,
        confidence=_CONFIDENCE[basis],
        reason=reason,
        evidence=evidence,
    )


def _evidence(numbers: Sequence[int], seen: dict[int, Sighting]) -> tuple[Evidence, ...]:
    found = (seen[n].evidence for n in numbers if n in seen)
    return tuple(dict.fromkeys(e for e in found if e is not None))


def _gender(entry: Entry, note: VoiceNote, seen: dict[int, Sighting]) -> Attributed[Gender]:
    default = VoiceDesign().gender
    titled = None if entry.is_group else gender_of_name(entry.name)
    if titled is not None:
        return Attributed(
            value=titled, basis=Basis.INFERRED, confidence=0.99, reason=f"Called {entry.name!r}."
        )
    if note.gender.value is not Sex.UNKNOWN and note.gender.basis is not Claim.UNKNOWN:
        return _attributed(note.gender, Gender(note.gender.value.value), default, seen)
    if entry.gender is not None:
        return Attributed(
            value=entry.gender,
            basis=Basis.INFERRED,
            confidence=0.8,
            reason="From how the story refers to them.",
        )
    return default


def _traits(sightings: Sequence[Sighting]) -> tuple[Trait, ...]:
    """What the book tells about somebody, with the quotation for the reviewer."""
    known: dict[tuple[str, str], Trait] = {}
    for seen in sorted(_most_useful(sightings), key=lambda s: s.evidence is None):
        name = _TRAIT_NAMES.get(seen.about)
        if name is None or not seen.learnt:
            continue
        basis = Basis.DOCUMENTED if seen.evidence else Basis.INFERRED
        known.setdefault(
            (name, seen.learnt.lower()),
            Trait(
                attribute=name,
                detail=Attributed(
                    value=seen.learnt,
                    basis=basis,
                    confidence=_CONFIDENCE[basis],
                    reason="" if seen.evidence else "The quotation given for it was not found.",
                    evidence=(seen.evidence,) if seen.evidence else (),
                ),
            ),
        )
    return tuple(known.values())[:_MOST_TRAITS]


def _phases(
    stages: Sequence[StageNote],
    design: VoiceDesign,
    seen: dict[int, Sighting],
    index: BookIndex,
) -> tuple[VoicePhase, ...]:
    """Stages of life with proof in the text. One stage is no change, so it takes two."""
    phases: list[VoicePhase] = []
    for stage in sorted(stages, key=lambda s: s.paragraph):
        evidence = _evidence(stage.observations, seen)
        passage = index.get(stage.paragraph)
        if passage is None or not evidence:
            continue
        reason = stage.reason or stage.label

        def staged(
            value: T, reason: str = reason, proof: tuple[Evidence, ...] = evidence
        ) -> Attributed[T]:
            return Attributed(
                value=value, basis=Basis.INFERRED, confidence=0.6, reason=reason, evidence=proof
            )

        phases.append(
            VoicePhase(
                label=stage.label,
                chapter=passage.chapter.index,
                paragraph=passage.paragraph.index,
                design=design.model_copy(
                    update={
                        "age": staged(_age(stage.age) or design.age.value),
                        "pitch": staged(_within(stage.pitch, -1, 1)),
                        "pace": staged(_within(stage.pace, 0.7, 1.4)),
                        "energy": staged(_within(stage.energy, 0, 1)),
                        "timbre": staged(tuple(dict.fromkeys(stage.timbre))[:3]),
                    }
                ),
                glide=stage.gradual and bool(phases),
            )
        )
    return tuple(phases) if len(phases) >= 2 else ()


def _age(value: float) -> int | None:
    return round(value) if 1 <= value <= 120 else None


def _within(value: float, low: float, high: float) -> float:
    return min(max(value, low), high)
