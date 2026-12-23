"""The forms a language model fills in. Labels, numbers and short quotations, never the text.

Two rules shape them. Values outside a vocabulary fall back to a harmless one, because one
odd word must not cost a whole answer. And the last field of every list item is short:
constrained decoding tends to end a list after an item that ends in free text.

The descriptions reach the model with the form but are not part of the key under which an
answer is stored: rewording one here keeps every stored answer, rewording a prompt does not.
"""

from enum import StrEnum
from typing import Annotated, Any, TypeVar

from pydantic import BaseModel, BeforeValidator, Field

from recitara.domain.delivery import Emotion, Loudness, Vocalisation
from recitara.domain.script import Room
from recitara.domain.voice import Timbre

E = TypeVar("E", bound=StrEnum)


def one_of(default: StrEnum) -> BeforeValidator:
    """Accept any spelling of a member; anything else becomes ``default``."""
    vocabulary = type(default)

    def read(value: Any) -> Any:
        try:
            return vocabulary(str(value).strip().lower().replace(" ", "_"))
        except ValueError:
            return default

    return BeforeValidator(read)


def _known(vocabulary: type[StrEnum]) -> BeforeValidator:
    """Keep the members of a list that belong to the vocabulary."""
    members = {member.value for member in vocabulary}

    def read(value: Any) -> Any:
        items = value if isinstance(value, list) else []
        return [low for item in items if (low := str(item).strip().lower()) in members]

    return BeforeValidator(read)


def _number(default: float) -> BeforeValidator:
    def read(value: Any) -> Any:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    return BeforeValidator(read)


def _whole(value: Any) -> Any:
    try:
        return round(float(str(value).strip(" []")))
    except (ValueError, OverflowError):
        return 0


def _text(value: Any) -> Any:
    return "" if value is None else str(value).strip()


Text = Annotated[str, BeforeValidator(_text)]
Number = Annotated[float, _number(0.0)]
Whole = Annotated[int, BeforeValidator(_whole)]
Half = Annotated[float, _number(0.5)]
One = Annotated[float, _number(1.0)]


class Sex(StrEnum):
    """Gender as far as the text tells."""

    FEMALE = "female"
    MALE = "male"
    UNKNOWN = "unknown"


class Weight(StrEnum):
    """How important somebody is to the story."""

    MAIN = "main"
    SUPPORTING = "supporting"
    MINOR = "minor"


class Topic(StrEnum):
    """What an observation is about."""

    AGE = "age"
    GENDER = "gender"
    VOICE = "voice"
    ACCENT = "accent"
    MANNER = "manner"
    ROLE = "role"
    RELATIONSHIP = "relationship"
    LIFE_STAGE = "life_stage"


class Claim(StrEnum):
    """How a value is known."""

    DOCUMENTED = "documented"
    INFERRED = "inferred"
    UNKNOWN = "unknown"


# --- Pass 1a: who is in this part of the book ------------------------------------------


class Observation(BaseModel):
    """One thing the text says about a person."""

    about: Annotated[Topic, one_of(Topic.MANNER)] = Topic.MANNER
    learnt: Text = Field(default="", description="What it tells us, in a few words")
    quote: Text = Field(default="", description="Exact words from the text, at most 15")
    paragraph: Whole = Field(default=0, description="Number in front of the paragraph")


class PersonNote(BaseModel):
    """Somebody who appears in this part of the book."""

    name: Text = Field(description="The fullest name the text uses")
    aliases: list[Text] = Field(default=[], description="Every other name or description used")
    is_group: bool = False
    speaks: bool = Field(default=True, description="Says at least one line aloud")
    gender: Annotated[Sex, one_of(Sex.UNKNOWN)] = Sex.UNKNOWN
    observations: list[Observation] = []
    weight: Annotated[Weight, one_of(Weight.MINOR)] = Weight.MINOR


class PeopleNotes(BaseModel):
    """Answer to ``people.md``."""

    people: list[PersonNote]
    storyteller: Text = Field(
        default="", description="Name of the character telling the story as 'I', else empty"
    )


# --- Pass 1b: which of them are the same -------------------------------------------------


class SamePerson(BaseModel):
    """Entries that are one person."""

    name: Text = Field(description="The name to show")
    reason: Text = ""
    entries: list[Whole]


class MergeNotes(BaseModel):
    """Answer to ``merge.md``."""

    people: list[SamePerson]
    storyteller_entry: Whole = Field(default=0, description="Entry of the 'I', or 0")


# --- Pass 1c: how they sound ---------------------------------------------------------------


class ValueNote(BaseModel):
    """How one value is known. The value itself is added by the subclasses."""

    basis: Annotated[Claim, one_of(Claim.UNKNOWN)] = Claim.UNKNOWN
    reason: Text = Field(default="", description="One short sentence")
    observations: list[Whole] = Field(default=[], description="Numbers of the observations")


class SexNote(ValueNote):
    """Gender of the voice."""

    value: Annotated[Sex, one_of(Sex.UNKNOWN)] = Sex.UNKNOWN


class NumberNote(ValueNote):
    """Age, pitch, pace or energy."""

    value: Number = 0.0


class TimbreNote(ValueNote):
    """Colour of the voice."""

    value: Annotated[list[Timbre], _known(Timbre)] = []


class AccentNote(ValueNote):
    """Language variety."""

    value: Text = Field(default="", description="Language tag such as en-GB, or empty")


class StageNote(BaseModel):
    """A stretch of life in which somebody sounds different."""

    label: Text = ""
    paragraph: Whole = Field(description="Where it begins")
    age: Whole = 0
    pitch: Number = 0.0
    pace: One = 1.0
    energy: Half = 0.5
    timbre: Annotated[list[Timbre], _known(Timbre)] = []
    reason: Text = ""
    observations: list[Whole] = []
    gradual: bool = False


class VoiceNote(BaseModel):
    """A casting director's notes on one person."""

    id: Text
    summary: Text = Field(default="", description="Who they are, one sentence")
    description: Text = Field(default="", description="How the voice sounds, 1-2 sentences")
    gender: SexNote = SexNote()
    age: NumberNote = NumberNote()
    pitch: NumberNote = NumberNote()
    pace: NumberNote = NumberNote(value=1.0)
    energy: NumberNote = NumberNote(value=0.5)
    timbre: TimbreNote = TimbreNote()
    accent: AccentNote = AccentNote()
    stages: list[StageNote] = []
    weight: Annotated[Weight, one_of(Weight.SUPPORTING)] = Weight.SUPPORTING


class VoiceNotes(BaseModel):
    """Answer to ``voices.md``."""

    voices: list[VoiceNote]


# --- Pass 2: who says each line, and how --------------------------------------------------


class LineKind(StrEnum):
    """What a quotation turned out to be."""

    SPEECH = "speech"
    THOUGHT = "thought"
    QUOTED = "quoted"


class NewSpeaker(BaseModel):
    """Somebody who speaks but is not in the cast yet."""

    name: Text
    about: Text = ""
    is_group: bool = False
    age: Whole = 0
    gender: Annotated[Sex, one_of(Sex.UNKNOWN)] = Sex.UNKNOWN


class LineNote(BaseModel):
    """Labels for one numbered piece."""

    number: Whole
    speaker: Text = Field(
        default="",
        description="Id from the cast, or a new speaker's name; narrator if kind is quoted",
    )
    kind: Annotated[LineKind, one_of(LineKind.SPEECH)] = LineKind.SPEECH
    said_how: Text = Field(default="", description="Exact words that tell how it is said")
    note: Text = Field(default="", description="Direction in a few words, or empty")
    emotion: Annotated[Emotion, one_of(Emotion.NEUTRAL)] = Emotion.NEUTRAL
    intensity: Half = 0.5
    loudness: Annotated[Loudness, one_of(Loudness.NORMAL)] = Loudness.NORMAL
    pace: One = 1.0
    vocalisations: Annotated[list[Vocalisation], _known(Vocalisation)] = []
    confidence: Half = 0.5


class LineNotes(BaseModel):
    """Answer to ``lines.md``."""

    new_speakers: list[NewSpeaker] = []
    lines: list[LineNote]


# --- Pass 3: where it happens and what is heard --------------------------------------------


class BackgroundNote(BaseModel):
    """A sound that runs on behind a scene."""

    sound: Text
    reason: Text = ""
    quote: Text = ""
    paragraph: Whole = 0


class SceneNote(BaseModel):
    """A run of paragraphs in one place."""

    first_paragraph: Whole = Field(
        description="A scene begins with a whole paragraph. If the place changes in the middle "
        "of one, choose the nearer border"
    )
    last_paragraph: Whole
    setting: Text = ""
    mood: Text = ""
    background: list[BackgroundNote] = []
    room: Annotated[Room, one_of(Room.NONE)] = Field(
        default=Room.NONE,
        description="Where the characters' voices sound; the narrator always stays close",
    )


class CueNote(BaseModel):
    """A sound that happens at one moment."""

    sound: Text = Field(
        description="Also a groan, laughter or snoring that is told and not spoken as a line; "
        "never words"
    )
    quote: Text = Field(description="Exact words that mention it, at most 8")
    reason: Text = ""
    paragraph: Whole


class SceneNotes(BaseModel):
    """Answer to ``scenes.md``."""

    scenes: list[SceneNote]
    cues: list[CueNote] = []
