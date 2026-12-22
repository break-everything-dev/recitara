"""Guest script for Pocket TTS. See ``guest.py`` for how it is called."""

from functools import cache
from typing import Any

import torch  # type: ignore[import-not-found]
from pocket_tts import TTSModel  # type: ignore[import-not-found]


@cache
def _model() -> Any:
    return TTSModel.load_model()


@cache
def _voice(name: str) -> Any:
    return _model().get_state_for_audio_prompt(name)


def download(voices: list[str]) -> None:
    """Fetch the weights and the preset voices."""
    for name in voices:
        _voice(name)


def speak(text: str, voice: str, seed: int) -> tuple[Any, int]:
    """Say ``text`` with a preset voice."""
    torch.manual_seed(seed)
    audio = _model().generate_audio(_voice(voice), text)
    return audio.float().cpu().numpy(), _model().sample_rate
