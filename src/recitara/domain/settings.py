"""Everything the user can choose about a production.

This is the one place that says what a setting does, in which limits and in which unit. The
window and the command line show these words (``contract.settings``), so they are written for
listeners: what will they notice?
"""

from enum import StrEnum

from pydantic import Field

from recitara.domain.base import Model


class CastMode(StrEnum):
    """Who reads."""

    FULL_CAST = "full_cast"
    SINGLE_READER = "single_reader"


class ReadingStyle(StrEnum):
    """How they read."""

    DRAMATIC = "dramatic"
    PLAIN = "plain"


class AudioFormat(StrEnum):
    """Containers and codecs we can write."""

    MP3 = "mp3"
    M4B = "m4b"
    M4A = "m4a"
    OPUS = "opus"
    FLAC = "flac"
    WAV = "wav"


class SoundscapeSettings(Model):
    """Background sound. Levels are amplitudes relative to the voice (0.05 = -26 dB)."""

    enabled: bool = Field(
        default=True,
        description="Background sounds and effects, such as rain or a closing door. Off leaves "
        "only the voices.",
    )
    bed_level: float = Field(
        default=0.05,
        ge=0,
        le=1,
        description="How loud the sound behind a whole scene is, compared with the voice. Low "
        "values stay at the edge of attention, 0 is silence.",
        json_schema_extra={"unit": "share"},
    )
    cue_level: float = Field(
        default=0.5,
        ge=0,
        le=1,
        description="How loud a sound gets at the words that mention it, compared with the voice.",
        json_schema_extra={"unit": "share"},
    )
    room_acoustics: bool = Field(
        default=True,
        description="Characters sound as if they were in the room of their scene: a church "
        "echoes, a bedroom does not. The narrator never does.",
    )


class PauseSettings(Model):
    """Silences in seconds, before being scaled by context.

    The defaults follow people reading aloud; see ``docs/rendering.md``.
    """

    sentence: float = Field(
        default=0.6,
        ge=0,
        le=5,
        description="Silence between two sentences. More makes the reading calmer, less makes "
        "it hurry. Commas and “she said” get a part of it.",
        json_schema_extra={"unit": "seconds"},
    )
    paragraph: float = Field(
        default=1.15,
        ge=0,
        le=5,
        description="Silence between two paragraphs.",
        json_schema_extra={"unit": "seconds"},
    )
    speaker_change: float = Field(
        default=0.6,
        ge=0,
        le=5,
        description="Silence before somebody else answers in a conversation. Quick exchanges "
        "get less.",
        json_schema_extra={"unit": "seconds"},
    )
    scene_break: float = Field(
        default=2.4,
        ge=0,
        le=10,
        description="Silence where the book leaves a gap or prints * * * between two scenes.",
        json_schema_extra={"unit": "seconds"},
    )
    after_heading: float = Field(
        default=1.6,
        ge=0,
        le=10,
        description="Silence after the title of a chapter has been read.",
        json_schema_extra={"unit": "seconds"},
    )
    chapter_end: float = Field(
        default=2.5,
        ge=0,
        le=10,
        description="Silence after the last word of a chapter, before the next one begins.",
        json_schema_extra={"unit": "seconds"},
    )


class ValidationSettings(Model):
    """How strictly each clip is checked."""

    enabled: bool = Field(
        default=True,
        description="Every recorded line is listened to and compared with the text, and "
        "recorded again if it does not match. Off is quicker, but nobody notices a wrong or "
        "missing word.",
    )
    recogniser: str = Field(
        default="auto",
        description="Which speech recognition model listens. auto takes the one that finds "
        "mistakes best; others can be slower or overlook more.",
        json_schema_extra={
            "accepts": "auto, none, or the name of a Whisper model such as small.en; that of a "
            "repository on huggingface.co or a folder works, too, but nobody has verified those"
        },
    )
    min_match: float = Field(
        default=0.9,
        ge=0,
        le=1,
        description="How much of a line has to be understood for it to count as right. Higher "
        "finds more slips of the tongue, and doubts more lines that are fine.",
        json_schema_extra={"unit": "share"},
    )
    max_retries: int = Field(
        default=2,
        ge=0,
        le=10,
        description="How often a line that failed is recorded again before it is shown to you.",
        json_schema_extra={"unit": "times"},
    )


class OutputSettings(Model):
    """What lands on disk."""

    formats: tuple[AudioFormat, ...] = Field(
        default=(AudioFormat.MP3,),
        description="Which kinds of audio file are written. mp3 plays everywhere, m4b is one "
        "file with chapter marks, opus is the smallest, flac and wav lose nothing.",
    )
    one_file_per_chapter: bool = Field(
        default=True,
        description="One file for each chapter; off writes the whole book into one. M4B is "
        "always one file with chapter marks.",
    )
    name_source: bool = Field(
        default=True,
        description="The web address that the text came from goes into the files and into "
        "credits.txt. Switch it off before you pass on a book of Project Gutenberg: their name may "
        "only go along under their terms.",
    )
    sample_rate: int = Field(
        default=44100,
        ge=16000,
        le=192000,
        description="Resolution of the sound in time. 44100 is that of a CD, and more is hardly "
        "ever heard. Only FLAC and WAV keep more than 48000.",
        json_schema_extra={"unit": "Hz"},
    )
    bit_depth: int = Field(
        default=16,
        description="Resolution of the loudness in FLAC and WAV files. 16 is that of a CD; 24 is "
        "for people who go on working with the sound.",
        json_schema_extra={"choices": [16, 24], "unit": "bit"},
    )
    bitrate_kbps: int = Field(
        default=128,
        ge=32,
        le=320,
        description="Quality of MP3, M4B, M4A and Opus files, and their size. 64 is small, 128 "
        "good, 320 the best.",
        json_schema_extra={"unit": "kbit/s"},
    )
    loudness_lufs: float = Field(
        default=-19.0,
        ge=-31,
        le=-9,
        description="How loud the finished chapters are as a whole. -19 is usual for audiobooks; "
        "-16 is louder, like most podcasts.",
        json_schema_extra={"unit": "LUFS"},
    )
    peak_dbtp: float = Field(
        default=-3.0,
        ge=-9,
        le=0,
        description="How loud the loudest moment may be. Closer to 0, some players crackle.",
        json_schema_extra={"unit": "dBTP"},
    )


class ProductionSettings(Model):
    """One production of one book."""

    cast_mode: CastMode = Field(
        default=CastMode.FULL_CAST,
        description="Who reads. With full_cast every character has a voice of their own, like a "
        "radio play; with single_reader the narrator reads everything.",
    )
    reading_style: ReadingStyle = Field(
        default=ReadingStyle.DRAMATIC,
        description="How they read. dramatic: they whisper, shout and tremble where the book says "
        "so. plain: calm and even throughout.",
    )
    engine: str = Field(
        default="auto",
        description="The speech engine the voices come from. auto takes the best one that is "
        "ready and can read the language.",
        json_schema_extra={"accepts": "auto, or the id of an engine such as kokoro"},
    )
    language: str = Field(
        default="en",
        description="The language the book is written in. It decides which speech engines can "
        "read it, and how the words sound.",
        json_schema_extra={"accepts": "a language or its code, such as German, de or en-GB"},
    )
    seed: int = Field(
        default=7,
        ge=0,
        le=4_294_967_295,
        description="The number that chance begins with. The same number gives the same reading "
        "again; another one varies each line in another way.",
    )
    variation: float = Field(
        default=1.0,
        ge=0,
        le=1.5,
        description="How much pitch, speed, loudness and pauses vary from line to line, as they "
        "do when people read. More is livelier, then restless; 0 leaves every line as the "
        "engine says it.",
    )
    soundscape: SoundscapeSettings = SoundscapeSettings()
    pauses: PauseSettings = PauseSettings()
    validation: ValidationSettings = ValidationSettings()
    output: OutputSettings = OutputSettings()
