"""Speech recognition with faster-whisper, tuned to report rather than to guess."""

import importlib
import importlib.util
import threading
from collections.abc import Iterable, Sequence
from math import gcd
from typing import TYPE_CHECKING, Any

import numpy as np
from scipy.signal import resample_poly

from recitara.domain.clip import AudioClip, Samples
from recitara.internet import OfflineError, allow
from recitara.paths import models_dir
from recitara.ports import HeardWord, RecitaraError, Recogniser

if TYPE_CHECKING:
    from faster_whisper import WhisperModel
    from faster_whisper.transcribe import Segment

BACKEND = "faster-whisper"
_WEIGHTS = "https://huggingface.co"
_SAMPLE_RATE = 16_000
_MARGIN_S = 0.3
"""Silence added around a clip. Whisper misses words that touch the edge of a recording."""


_BEST_LISTENER = "base.en"
"""Not the biggest model, on purpose. Bigger ones know the language so well that they repair
what they hear: they leave out a phrase that was said twice and fill in a word that was
dropped. The measurements are in ``docs/validation.md``."""


def create_recogniser(name: str = "auto") -> Recogniser | None:
    """Return a recogniser, or ``None`` if none is installed. ``auto`` picks the best.

    Other names are those of Whisper models: ``small.en``, ``distil-large-v3``, optionally
    with their backend, ``faster-whisper:small.en``. ``none`` switches recognition off.
    """
    backend, _, model = name.strip().rpartition(":")
    if backend not in ("", BACKEND):
        raise RecogniserError(f"Unknown recogniser '{backend}'. Only '{BACKEND}' is supported.")
    if model == "none" or importlib.util.find_spec("faster_whisper") is None:
        return None
    return WhisperRecogniser(_BEST_LISTENER if model == "auto" else model, device=_best_device())


class RecogniserError(RecitaraError):
    """The recognition model could not be loaded."""


class WhisperRecogniser:
    """Transcribes clips with one Whisper model, loaded on first use.

    The expected text is never given to the model as a hint: it would then hear what is on
    the page even where the voice said something else.
    """

    def __init__(self, model: str, *, device: str = "cpu") -> None:
        self._model_name = model
        self._device = device
        self._models: dict[str, WhisperModel] = {}
        self._lock = threading.Lock()

    @property
    def name(self) -> str:
        """Backend and model, e.g. ``faster-whisper:small.en``."""
        return f"{BACKEND}:{self._model_name}"

    def transcribe(self, clip: AudioClip, *, language: str = "en") -> Sequence[HeardWord]:
        """Return the words heard, in order, with their times in ``clip``."""
        language = language.split("-", maxsplit=1)[0].lower()
        samples = _prepare(clip)
        if not samples.any():
            return []
        with self._lock:
            segments, _ = self._model_for(language).transcribe(
                samples,
                language=language,
                beam_size=1,
                temperature=0.0,
                condition_on_previous_text=False,
                word_timestamps=True,
            )
            return _words(segments, clip.duration_s)

    def _model_for(self, language: str) -> "WhisperModel":
        # The '.en' models are better at English and useless at anything else.
        name = self._model_name if language == "en" else self._model_name.removesuffix(".en")
        if name not in self._models:
            self._models[name] = _load(name, self._device)
        return self._models[name]


def _best_device() -> str:
    backend = importlib.import_module("ctranslate2")
    return "cuda" if backend.get_cuda_device_count() else "cpu"


def _words(segments: Iterable["Segment"], duration_s: float) -> list[HeardWord]:
    """Return whole words, with times relative to the clip without its margin."""
    words: list[HeardWord] = []
    for piece in (piece for segment in segments for piece in segment.words or ()):
        start = min(duration_s, max(0.0, float(piece.start) - _MARGIN_S))
        end = min(duration_s, max(0.0, float(piece.end) - _MARGIN_S))
        text = piece.word.strip()
        if words and not piece.word.startswith(" "):
            # Whisper splits '£50,000' and "o'clock" into pieces; only the first has a space.
            last = words.pop()
            start, text = last.start_s, last.text + text
        words.append(HeardWord(text, start, end, float(piece.probability)))
    return words


def _prepare(clip: AudioClip) -> Samples:
    """Return mono samples at Whisper's rate, with a margin of silence."""
    samples = np.nan_to_num(clip.samples.astype(np.float32), posinf=0.0, neginf=0.0)
    if samples.ndim == 2:
        samples = samples.mean(axis=1)
    if clip.sample_rate != _SAMPLE_RATE and len(samples):
        divisor = gcd(clip.sample_rate, _SAMPLE_RATE)
        samples = resample_poly(samples, _SAMPLE_RATE // divisor, clip.sample_rate // divisor)
    margin = np.zeros(int(_MARGIN_S * _SAMPLE_RATE), dtype=np.float32)
    return np.concatenate([margin, samples, margin]).astype(np.float32)


def _load(name: str, device: str) -> "WhisperModel":
    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model

    options: dict[str, Any] = {"cache_dir": str(models_dir())}
    try:
        try:
            folder = download_model(name, local_files_only=True, **options)
        except OSError:  # Not on disk yet. Asking first saves a network call per start.
            allow(_WEIGHTS, f"download the listening model {name}")
            folder = download_model(name, **options)
        compute = "float16" if device == "cuda" else "int8"
        return WhisperModel(folder, device=device, compute_type=compute)
    except OfflineError:
        raise
    except Exception as error:
        raise RecogniserError(
            f"The recognition model '{name}' could not be loaded: {error}. Check the name "
            "(validation.recogniser) and your internet connection, or go without checking: set "
            "validation.enabled to off in the settings of the book."
        ) from error
