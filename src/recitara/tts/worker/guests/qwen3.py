"""Guest script for Qwen3-TTS. See ``guest.py`` for how it is called.

Two models take turns: one invents a voice from a description, the other speaks with a
recording of it. Only one is in memory at a time, to save graphics memory.
"""

import gc
from functools import lru_cache
from typing import Any

import torch  # type: ignore[import-not-found]
from huggingface_hub import snapshot_download
from qwen_tts import Qwen3TTSModel  # type: ignore[import-not-found]

DESIGNER = ("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", "5ecdb67327fd37bb2e042aab12ff7391903235d3")
READER = ("Qwen/Qwen3-TTS-12Hz-0.6B-Base", "5d83992436eae1d760afd27aff78a71d676296fc")


@lru_cache(maxsize=1)
def _load(repository: str, revision: str) -> Any:
    on_card = torch.cuda.is_available()
    return Qwen3TTSModel.from_pretrained(
        snapshot_download(repository, revision=revision, local_files_only=True),
        device_map="cuda:0" if on_card else "cpu",
        dtype=torch.bfloat16,
        attn_implementation="sdpa",
    )


def _switch_to(model: tuple[str, str]) -> Any:
    """Make room before loading, instead of holding both for a moment."""
    if _current and _current[0] != model:
        _load.cache_clear()
        _reference.cache_clear()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    _current[:] = [model]
    return _load(*model)


_current: list[tuple[str, str]] = []


@lru_cache(maxsize=64)
def _reference(audio: str, text: str) -> Any:
    return _load(*READER).create_voice_clone_prompt(ref_audio=audio, ref_text=text)


def download() -> None:
    """Fetch the weights of both models."""
    for repository, revision in (READER, DESIGNER):
        snapshot_download(repository, revision=revision)


def design(description: str, text: str, language: str, seed: int) -> tuple[Any, int]:
    """Invent a voice and let it say ``text``."""
    model = _switch_to(DESIGNER)
    torch.manual_seed(seed)
    audio, rate = model.generate_voice_design(text=text, language=language, instruct=description)
    return audio[0], rate


def speak(
    text: str, language: str, reference_audio: str, reference_text: str, seed: int
) -> tuple[Any, int]:
    """Say ``text`` in the voice of the reference recording."""
    model = _switch_to(READER)
    torch.manual_seed(seed)
    audio, rate = model.generate_voice_clone(
        text=text,
        language=language,
        voice_clone_prompt=_reference(reference_audio, reference_text),
        # Now and then such a model forgets to stop. Speech needs under one token per letter.
        max_new_tokens=100 + 2 * len(text),
    )
    return audio[0], rate
