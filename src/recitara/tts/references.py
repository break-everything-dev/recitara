"""Recordings of real readers for engines that copy a voice.

They come from VCTK, a corpus of 110 speakers released under CC BY 4.0, in the copy that
Kyutai publishes for exactly this purpose. Piper's British voice was trained on the same
people, so its measured voice cards describe these recordings as well.
"""

from collections.abc import Sequence
from pathlib import Path

from recitara.domain.voice import VoiceCard
from recitara.fetch import fetch
from recitara.paths import models_dir
from recitara.tts.voicedata import load_voices

_HOST = "https://huggingface.co/kyutai/tts-voices/resolve/323332d33f997de8394f24a193e1a76df720e01a"
_PIPER_VCTK = "en_GB-vctk-medium/"


def reference_voices() -> Sequence[VoiceCard]:
    """Who can be copied, best first."""
    return [
        voice.card.model_copy(update={"id": voice.card.id.removeprefix(_PIPER_VCTK)})
        for voice in load_voices("piper")
        if voice.card.id.startswith(_PIPER_VCTK)
    ]


def reference_clip(speaker: str) -> Path:
    """Return about ten seconds of ``speaker``, downloading them the first time."""
    target = models_dir() / "voices" / f"vctk-{speaker}.wav"
    what = f"the recording of the reader {speaker}, whom Chatterbox was to imitate"
    return fetch(f"{_HOST}/vctk/{speaker}_023.wav", target, what=what)
