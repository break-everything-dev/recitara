"""Checks the audio against the text."""

from recitara.domain.clip import AudioClip
from recitara.domain.report import ClipReport
from recitara.domain.settings import ValidationSettings
from recitara.ports import Recogniser


def create_recogniser(name: str = "auto") -> Recogniser | None:
    """Return a recogniser, or ``None`` if none is installed. ``auto`` picks the best."""
    raise NotImplementedError


def check_clip(
    clip: AudioClip,
    *,
    utterance_id: str,
    segment_ids: tuple[str, ...],
    speaker: str,
    expected: str,
    recogniser: Recogniser | None,
    settings: ValidationSettings,
    language: str = "en",
    quiet: bool = False,
) -> ClipReport:
    """Test that a clip is audible and says ``expected``.

    ``quiet`` relaxes the level test for lines that are meant to be whispered.
    """
    raise NotImplementedError
