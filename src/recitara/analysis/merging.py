"""Pass 1, second part: find out which notes are about the same person.

Names alone settle most of it. The model is asked about the rest, and its answer passes
the same guards, because joining two people cannot be undone by reading on.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from recitara.analysis.answers import MergeNotes, Topic, Weight
from recitara.analysis.names import (
    clearly_different,
    is_generic,
    most_complete,
    parse_name,
    same_name,
)
from recitara.analysis.passages import Budget, estimate_tokens, share_context
from recitara.analysis.people import Entry
from recitara.analysis.questions import Questions, load_prompt
from recitara.ports import UnusableAnswerError

_MOST_TEXT = 60_000
_MOST_ANSWER = 12_000
_ANSWER_TOKENS_PER_ENTRY = 40
_NOTES_PER_ENTRY = 3
_TELLING = (Topic.RELATIONSHIP, Topic.ROLE, Topic.LIFE_STAGE)
"""Topics that help to recognise somebody under another name."""


@dataclass(frozen=True, slots=True)
class People:
    """Everybody in the book, once, and who of them tells it."""

    entries: list[Entry]
    storyteller: Entry | None = None


def join_entries(
    title: str, entries: Sequence[Entry], storytellers: Sequence[str], questions: Questions
) -> People:
    """Join all notes about one person into one entry."""
    joined = _join_by_name(entries)
    told_by = list(dict.fromkeys(storytellers))
    # Within one part the model has told people apart already.
    parts = {part for entry in joined for part in entry.parts}
    if len(joined) < 2 or len(parts) == 1:
        return People(joined, _find(joined, told_by))
    asked = _ask(title, joined, told_by, questions)
    if asked is None:
        return People(joined, _find(joined, told_by))
    return _apply(asked[0], joined, asked[1], told_by)


def returning(
    title: str, strangers: Sequence[Entry], entries: Sequence[Entry], questions: Questions
) -> dict[int, str]:
    """Ask who of ``entries`` is somebody from an earlier book, under a name it did not use.

    Returns the known id by position in ``entries``.
    """
    asked = _ask(title, [*strangers, *entries], [], questions)
    if asked is None:
        return {}
    notes, listed = asked
    positions = {id(entry): n for n, entry in enumerate(entries)}
    found: dict[int, str] = {}
    for group in notes.people:
        members = [listed[n - 1] for n in dict.fromkeys(group.entries) if 1 <= n <= len(listed)]
        known = next((m for m in members if m.known_id), None)
        for member in members:
            if known is not None and not member.known_id and may_be_one(known, member):
                found[positions[id(member)]] = known.known_id
    return found


def _ask(
    title: str, entries: Sequence[Entry], told_by: Sequence[str], questions: Questions
) -> tuple[MergeNotes, list[Entry]] | None:
    """Put the list to the model. ``None`` if it has no usable answer.

    Names have been compared already by then. Two voices for one person is a blemish, not a
    reason to stop.
    """
    budget = share_context(
        questions.context_tokens,
        load_prompt("merge").system.template,
        most_text=_MOST_TEXT,
        most_answer=_MOST_ANSWER,
    )
    listed = _as_many_as_fit(entries, budget)
    try:
        notes = questions.ask(
            "merge",
            MergeNotes,
            max_output_tokens=budget.answer_tokens,
            title=title,
            storyteller=f"In some parts the story seems to be told by: {', '.join(told_by)}.\n"
            if told_by
            else "",
            entries="\n".join(_line(n, entry) for n, entry in enumerate(listed, start=1)),
        )
    except UnusableAnswerError:
        return None
    return notes, listed


def may_be_one(a: Entry, b: Entry) -> bool:
    """Whether two entries can be one person at all, whatever a model says."""
    if a.known_id and b.known_id:
        return False
    if a.is_group != b.is_group:
        return False
    if a.gender and b.gender and a.gender is not b.gender:
        return False
    shared = {n.lower() for n in a.names} & {n.lower() for n in b.names}
    if clearly_different(a.name, b.name) and not shared:
        return False
    # With both in front of it, the model gave them separate entries under proper names.
    return not any(
        parse_name(a.parts[part]).is_proper and parse_name(b.parts[part]).is_proper
        for part in a.parts.keys() & b.parts.keys()
    )


def _join_by_name(entries: Sequence[Entry]) -> list[Entry]:
    joined: list[Entry] = []
    for entry in entries:
        fitting = [
            other
            for other in joined
            if may_be_one(entry, other) and any(_same(entry.name, name) for name in other.names)
        ]
        if len(fitting) == 1:
            _absorb(fitting[0], entry)
        else:
            joined.append(entry)
    return joined


def _apply(
    notes: MergeNotes, entries: list[Entry], listed: list[Entry], told_by: Sequence[str]
) -> People:
    teller_number = notes.storyteller_entry if told_by else 0
    storyteller = listed[teller_number - 1] if 1 <= teller_number <= len(listed) else None
    absorbed: set[int] = set()
    for group in notes.people:
        numbers = [n for n in dict.fromkeys(group.entries) if 1 <= n <= len(listed)]
        members = [m for n in numbers if id(m := listed[n - 1]) not in absorbed]
        members.sort(key=lambda m: not m.speaks)
        for other in members[1:]:
            if may_be_one(members[0], other):
                _absorb(members[0], other)
                absorbed.add(id(other))
                storyteller = members[0] if storyteller is other else storyteller
        if members:
            _rename(members[0], group.name)
    return People([entry for entry in entries if id(entry) not in absorbed], storyteller)


def _absorb(into: Entry, entry: Entry) -> None:
    into.names = list(dict.fromkeys([*into.names, *entry.names]))
    into.gender = into.gender or entry.gender
    into.speaks = into.speaks or entry.speaks
    into.weight = min(into.weight, entry.weight, key=list(Weight).index)
    # Parts overlap by a few paragraphs, so the same words may have been noted twice.
    known = {(seen.about, seen.evidence) for seen in into.sightings if seen.evidence}
    into.sightings += [s for s in entry.sightings if (s.about, s.evidence) not in known]
    into.parts = {**entry.parts, **into.parts}


def _rename(entry: Entry, name: str) -> None:
    """Show the model's name if the book uses it, else the most complete one we have."""
    known = {n.lower(): n for n in entry.names}
    shown = known.get(name.lower()) or most_complete(entry.names)
    entry.names = [shown, *(n for n in entry.names if n != shown)]


def _same(one: str, other: str) -> bool:
    return not is_generic(one) and (one.lower() == other.lower() or same_name(one, other))


def _find(entries: Sequence[Entry], names: Sequence[str]) -> Entry | None:
    return next(
        (e for name in names for e in entries if any(_same(name, known) for known in e.names)), None
    )


def _as_many_as_fit(entries: Sequence[Entry], budget: Budget) -> list[Entry]:
    """The list for the model, speakers first. Whoever does not fit stays as they are."""
    listed: list[Entry] = []
    tokens = 0
    for entry in sorted(entries, key=lambda e: (not e.speaks, list(Weight).index(e.weight))):
        tokens += estimate_tokens(_line(len(listed) + 1, entry))
        answer = (len(listed) + 1) * _ANSWER_TOKENS_PER_ENTRY
        if tokens > budget.text_tokens or answer > budget.answer_tokens:
            break
        listed.append(entry)
    return listed


def _line(number: int, entry: Entry) -> str:
    """One entry of the list: short, but with what is needed to recognise somebody."""
    kind = "group" if entry.is_group else (entry.gender.value if entry.gender else "unknown")
    fields = [entry.name]
    if len(entry.names) > 1:
        fields.append(f"also: {'; '.join(entry.names[1:9])}")
    fields.append(f"{kind}, {'speaks' if entry.speaks else 'silent'}")
    telling = sorted(entry.sightings, key=lambda s: s.about not in _TELLING)[:_NOTES_PER_ENTRY]
    fields += [f"[{s.paragraph}] {s.learnt}" for s in telling]
    return f"{number}. {' | '.join(fields)}"
