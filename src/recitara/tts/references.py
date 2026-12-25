"""Recordings of real readers for engines that copy a voice.

They come from VCTK, a corpus of 110 speakers released under CC BY 4.0, in the copy that
Kyutai publishes for exactly this purpose. Piper's British voice was trained on the same
people, so its measured voice cards describe these recordings as well.
"""

from collections.abc import Sequence
from pathlib import Path

from recitara.domain.voice import VoiceCard
from recitara.fetch import fetch
from recitara.internet import host_of
from recitara.paths import models_dir
from recitara.ports import Progress
from recitara.tts.voicedata import load_voices

_HOST = "https://huggingface.co/kyutai/tts-voices/resolve/323332d33f997de8394f24a193e1a76df720e01a"
_PIPER_VCTK = "en_GB-vctk-medium/"
_NOT_THERE = frozenset({"p268", "p295", "p340", "p362"})
"""Readers whose recording is missing from that copy."""
_CLIP_MB = 1.1


def reference_voices() -> Sequence[VoiceCard]:
    """Who can be copied, best first."""
    return [
        voice.card.model_copy(update={"id": voice.card.id.removeprefix(_PIPER_VCTK)})
        for voice in load_voices("piper")
        if voice.card.id.startswith(_PIPER_VCTK)
        and voice.card.id.removeprefix(_PIPER_VCTK) not in _NOT_THERE
    ]


def missing_mb() -> float:
    """Return how much is still to be fetched until everybody can be copied."""
    return _CLIP_MB * sum(not _place(card.id).exists() for card in reference_voices())


def fetch_references(progress: Progress) -> None:
    """Fetch every reader who is not here yet, so that casting need not wait for the internet."""
    speakers = [card.id for card in reference_voices()]
    for number, speaker in enumerate(speakers):
        message = f"recordings of the readers it imitates, from {host_of(_HOST)}"
        progress.update("download", number, len(speakers), message)
        reference_clip(speaker)


def _place(speaker: str) -> Path:
    return models_dir() / "voices" / f"vctk-{speaker}.wav"


def reference_clip(speaker: str) -> Path:
    """Return about ten seconds of ``speaker``, downloading them the first time."""
    what = f"the recording of the reader {speaker}, whom Chatterbox was to imitate"
    return fetch(f"{_HOST}/vctk/{speaker}_023.wav", _place(speaker), what=what)
