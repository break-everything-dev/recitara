"""Everything the user can choose about a production."""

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

    enabled: bool = True
    bed_level: float = Field(default=0.05, ge=0, le=1)
    cue_level: float = Field(default=0.5, ge=0, le=1)
    room_acoustics: bool = True


class PauseSettings(Model):
    """Silences in seconds, before being scaled by context.

    The defaults follow people reading aloud; see ``docs/rendering.md``.
    """

    sentence: float = Field(default=0.58, ge=0, le=5)
    paragraph: float = Field(default=1.2, ge=0, le=5)
    speaker_change: float = Field(default=0.75, ge=0, le=5)
    scene_break: float = Field(default=2.4, ge=0, le=10)
    after_heading: float = Field(default=1.6, ge=0, le=10)
    chapter_end: float = Field(default=2.5, ge=0, le=10)


class ValidationSettings(Model):
    """How strictly each clip is checked."""

    enabled: bool = True
    recogniser: str = "auto"
    min_match: float = Field(
        default=0.9, ge=0, le=1, description="Share of words that must be recognised"
    )
    max_retries: int = Field(default=2, ge=0, le=10)


class OutputSettings(Model):
    """What lands on disk."""

    formats: tuple[AudioFormat, ...] = (AudioFormat.MP3,)
    one_file_per_chapter: bool = Field(
        default=True, description="M4B is always one file with chapter marks"
    )
    sample_rate: int = Field(default=44100, ge=16000, le=192000)
    bit_depth: int = Field(default=16, description="16 or 24; lossless formats only")
    bitrate_kbps: int = Field(default=128, ge=32, le=320, description="Lossy formats only")
    loudness_lufs: float = Field(default=-19.0, ge=-31, le=-9)
    peak_dbtp: float = Field(default=-3.0, ge=-9, le=0)


class ProductionSettings(Model):
    """One production of one book."""

    cast_mode: CastMode = CastMode.FULL_CAST
    reading_style: ReadingStyle = ReadingStyle.DRAMATIC
    engine: str = Field(default="auto", description="Speech engine id, or 'auto'")
    language: str = "en"
    seed: int = 7
    variation: float = Field(
        default=1.0,
        ge=0,
        le=1.5,
        description="How much pitch, speed, loudness and pauses vary from line to line, as they "
        "do when people read. 0 leaves every line as the engine says it",
    )
    soundscape: SoundscapeSettings = SoundscapeSettings()
    pauses: PauseSettings = PauseSettings()
    validation: ValidationSettings = ValidationSettings()
    output: OutputSettings = OutputSettings()
