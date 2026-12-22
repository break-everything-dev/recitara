"""Guest script for Chatterbox Turbo. See ``guest.py`` for how it is called."""

from functools import cache, lru_cache
from typing import Any

import torch  # type: ignore[import-not-found]
from chatterbox.tts_turbo import ChatterboxTurboTTS  # type: ignore[import-not-found]
from huggingface_hub import snapshot_download


def _weights(offline: bool) -> str:
    folder = snapshot_download(
        "ResembleAI/chatterbox-turbo",
        revision="749d1c1a46eb10492095d68fbcf55691ccf137cd",
        ignore_patterns=["s3gen.safetensors"],  # the slower decoder that Turbo replaced
        local_files_only=offline,
    )
    return str(folder)


@cache
def _model() -> Any:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return ChatterboxTurboTTS.from_local(_weights(offline=True), device)


@lru_cache(maxsize=64)
def _voice(reference_audio: str) -> Any:
    _model().prepare_conditionals(reference_audio)
    return _model().conds


def download() -> None:
    """Fetch the weights."""
    _weights(offline=False)


def speak(text: str, reference_audio: str, seed: int) -> tuple[Any, int]:
    """Say ``text``, which may contain tags such as ``[laugh]``, in the reference's voice."""
    model = _model()
    model.conds = _voice(reference_audio)
    torch.manual_seed(seed)
    audio = model.generate(text)
    return audio.squeeze(0).float().cpu().numpy(), model.sr
