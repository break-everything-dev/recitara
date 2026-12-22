"""The complete reading without a language model: cast, scripts, sounds."""

from collections import Counter
from collections.abc import Collection, Mapping, Sequence

from recitara.analysis.passages import BookIndex
from recitara.analysis.rules.ages import age_of
from recitara.analysis.rules.delivery import delivery_of
from recitara.analysis.rules.directory import Directory, Person
from recitara.analysis.rules.people import find_people
from recitara.analysis.rules.sounds import SoundRules
from recitara.analysis.rules.speakers import Guess, SpeakerRules
from recitara.analysis.segmentation import Piece, to_segments
from recitara.domain.book import Book, Chapter
from recitara.domain.cast import NARRATOR_ID, UNKNOWN_ID, Cast, Character, CharacterRole
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.script import ChapterScript, Segment
from recitara.domain.voice import Gender, VoiceDesign
from recitara.ports import Progress

_MAIN_SHARE = 0.12
"""Share of all lines from which somebody counts as a main character."""
_SUPPORTING_LINES = 4


def read_by_rule(
    book: Book,
    pieces: Mapping[int, Sequence[Piece]],
    known: Cast | None,
    wanted: Collection[int],
    progress: Progress,
) -> tuple[list[Character], tuple[ChapterScript, ...]]:
    """Read the whole book by rule; scripts only for the ``wanted`` chapters."""
    index = BookIndex(book)
    directory = _with_known(find_people(book, pieces), known)
    storyteller = known.narrator_is if known and known.narrator_is else NARRATOR_ID
    rules = SpeakerRules(directory, storyteller=storyteller, may_add=True)
    guesses: dict[int, list[Guess | None]] = {}
    for done, chapter in enumerate(book.chapters):
        progress.update("characters", done, len(book.chapters), "Reading who speaks")
        guesses[chapter.index] = rules.attribute(chapter, pieces[chapter.index])
    lines = Counter(g.speaker for chapter in guesses.values() for g in chapter if g is not None)
    characters = [
        _character(person, directory, lines, book, index)
        for person in directory.people
        if lines[person.id]
    ]
    scripts: list[ChapterScript] = []
    sounds = SoundRules(index)
    for done, chapter in enumerate(book.chapters):
        progress.update("script", done, len(book.chapters), chapter.title)
        own = pieces[chapter.index]
        # Also for chapters nobody asked for: the forest of this one began in the last one.
        scenes, cues = sounds.read(chapter, own)
        if chapter.index in wanted:
            segments = _segments(chapter, own, guesses[chapter.index], index)
            scripts.append(
                ChapterScript(chapter=chapter.index, segments=segments, scenes=scenes, cues=cues)
            )
    return characters, tuple(scripts)


def _segments(
    chapter: Chapter, pieces: Sequence[Piece], guesses: Sequence[Guess | None], index: BookIndex
) -> tuple[Segment, ...]:
    segments = []
    for segment, piece, guess in zip(to_segments(chapter, pieces), pieces, guesses, strict=True):
        if guess is not None:
            speech = chapter.text[piece.start : piece.end]
            segment = segment.model_copy(
                update={
                    "speaker": guess.speaker,
                    "speaker_basis": guess.basis if guess.speaker != UNKNOWN_ID else Basis.DEFAULT,
                    "speaker_confidence": round(guess.confidence, 2),
                    "delivery": delivery_of(chapter, speech, guess, index),
                }
            )
        segments.append(segment)
    return tuple(segments)


def _with_known(found: Directory, known: Cast | None) -> Directory:
    """Give people the cast already has their old id, and everybody else a free one."""
    if known is None:
        return found
    directory = Directory.of(known)
    for person in found.people:
        old = next((p for name in person.names if (p := directory.find(name))), None)
        if old is not None and (person.gender is None or old.gender in (None, person.gender)):
            old.names += [name for name in person.names if name not in old.names]
        else:
            newcomer = directory.add(person.name)
            newcomer.names = person.names
            newcomer.gender, newcomer.is_group = person.gender, person.is_group
    return Directory(directory.people)


def _character(
    person: Person, directory: Directory, lines: Counter[str], book: Book, index: BookIndex
) -> Character:
    default = VoiceDesign()
    count = lines[person.id]
    if person.is_group:
        role = CharacterRole.GROUP
    elif count >= _MAIN_SHARE * lines.total():
        role = CharacterRole.MAIN
    else:
        role = CharacterRole.SUPPORTING if count >= _SUPPORTING_LINES else CharacterRole.MINOR
    gender = default.gender
    if person.gender is not None:
        gender = Attributed(
            value=person.gender,
            basis=Basis.INFERRED,
            confidence=0.85,
            reason=f"From the names and pronouns used for {person.name}.",
        )
    age = age_of(person, directory, book, index) or default.age
    return Character(
        id=person.id,
        name=person.name[:1].upper() + person.name[1:],
        aliases=tuple(person.names[1:]),
        role=role,
        design=default.model_copy(
            update={"gender": gender, "age": age, "description": _description(gender, age)}
        ),
    )


def _description(gender: Attributed[Gender], age: Attributed[int]) -> str:
    """The little that is known, in words for engines that design voices from text."""
    if gender.basis is Basis.DEFAULT:
        return ""
    is_child = age.basis is not Basis.DEFAULT and age.value < 16
    noun = {
        (Gender.FEMALE, True): "girl",
        (Gender.FEMALE, False): "woman",
        (Gender.MALE, True): "boy",
        (Gender.MALE, False): "man",
    }.get((gender.value, is_child))
    if noun is None:
        return ""
    return f"A {noun}." if age.basis is Basis.DEFAULT else f"A {noun} of about {age.value}."
