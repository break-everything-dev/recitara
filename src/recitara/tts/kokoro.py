"""Kokoro 82M: small, warm and accurate. The default engine.

A Kokoro voice is a table of style vectors, and vectors can be averaged. A character gets
a mix of two voices, which gives a large cast from a few good readers.
"""

import logging
import random
from collections.abc import Mapping, Sequence
from functools import lru_cache
from itertools import combinations
from typing import Any

import numpy as np
from pydantic import JsonValue

from recitara.domain.clip import AudioClip, Samples
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineTier
from recitara.domain.voice import EngineVoice, VoiceCard, VoiceDesign
from recitara.ports import SpeechRequest
from recitara.tts.base import CastFromCards, number
from recitara.tts.clips import SpeechError, to_clip
from recitara.tts.downloads import DownloadedEngine, ModelFile
from recitara.tts.matching import Candidate
from recitara.tts.memory import give_back, open_model
from recitara.tts.residual import shaping_for
from recitara.tts.voicedata import MeasuredVoice, load_voices

_RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
_MODEL = ModelFile(
    "kokoro-v1.0.onnx",
    f"{_RELEASE}/kokoro-v1.0.onnx",
    "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
)
_VOICES = ModelFile(
    "voices-v1.0.bin",
    f"{_RELEASE}/voices-v1.0.bin",
    "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
)
_SHARES = ((0.7, 0.3), (0.3, 0.7), (0.5, 0.5))
_SHORT_LINE = 12
"""Up to this many characters, a line is never slowed down. The model fills the extra time of
a single word with sounds of its own: a slow "Stop!" is heard as "and stop it"."""
_TAKE_SPREAD = 0.02
"""The model is deterministic. Another seed changes the speed by up to this share, which
is inaudible but gives a different take when the first one had a slip."""


class KokoroEngine(CastFromCards, DownloadedEngine):
    """Runs Kokoro in this process through ONNX Runtime."""

    info = EngineInfo(
        id="kokoro",
        name="Kokoro",
        tier=EngineTier.LOCAL,
        summary="Warm, clear readers at about real time on an ordinary processor. "
        "Mixes its voices, so a large cast stays distinct.",
        licence="Voices Apache-2.0; its pronunciation stage uses GPL-3.0 components. "
        "Finished audio may be sold.",
        homepage="https://github.com/thewh1teagle/kokoro-onnx",
        capabilities=EngineCapabilities(
            voice_blending=True, pace=True, deterministic=True, max_chars=280
        ),
        download_mb=354,
        realtime_factor=0.6,
        tested=True,
        recommended_for="Most books on most computers.",
    )
    package = "kokoro_onnx"
    files = (_MODEL, _VOICES)

    def __init__(self) -> None:
        super().__init__()
        self._model: Any = None

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        """The English voices, best first."""
        return [voice.card for voice in _table()] if language.startswith("en") else []

    def _release(self) -> None:
        """Forget the model."""
        self._model = None
        _mixed_style.cache_clear()
        give_back()

    def _candidates(self, design: VoiceDesign) -> list[Candidate]:
        cards = self.voices()
        alone = [Candidate({card.id: 1.0}, card) for card in cards]
        mixes = [
            _mix(first, second, *shares)
            for first, second in combinations(cards, 2)
            if first.accent == second.accent and first.gender is second.gender
            for shares in _SHARES
        ]
        return alone + mixes

    def _parts(self, voice: EngineVoice) -> Mapping[str, float]:
        return _blend(voice.params)

    def _engine_voice(self, match: Candidate, design: VoiceDesign) -> EngineVoice:
        natural = sum(share * _pace_of(name) for name, share in match.parts.items())
        blend: dict[str, JsonValue] = dict(match.parts)
        return EngineVoice(
            engine=self.info.id,
            params={"blend": blend, "speed": round(design.pace.value / natural, 3)},
            shaping=shaping_for(design, match.card),
            label=match.card.name,
        )

    def _speak(self, text: str, request: SpeechRequest) -> AudioClip:
        blend = _blend(request.voice.params)
        speed = number(request.voice.params, "speed", 1.0) * request.delivery.pace
        if request.seed:
            speed *= 1 + _TAKE_SPREAD * random.Random(request.seed).uniform(-1, 1)
        if len(text) <= _SHORT_LINE:
            speed = max(1.0, speed)
        model = self._load()
        samples, rate = model.create(
            text,
            voice=_mixed_style(model, tuple(sorted(blend.items()))),
            speed=min(2.0, max(0.5, speed)),
            lang=_dialect(blend),
            trim=False,
        )
        return to_clip(samples, rate)

    def _load(self) -> Any:
        if self._model is None:
            self._require_available()
            from kokoro_onnx import Kokoro

            logging.getLogger("phonemizer").setLevel(logging.ERROR)
            self._model = Kokoro.from_session(open_model(_MODEL.path), str(_VOICES.path))
        return self._model


def _table() -> tuple[MeasuredVoice, ...]:
    return load_voices("kokoro")


def _pace_of(name: str) -> float:
    return next((voice.pace for voice in _table() if voice.card.id == name), 1.0)


def _mix(a: VoiceCard, b: VoiceCard, share_a: float, share_b: float) -> Candidate:
    """Predict how two voices sound together: in between, in every respect."""
    leading = a if share_a >= share_b else b
    timbre = a.timbre + b.timbre if share_a == share_b else leading.timbre
    card = leading.model_copy(
        update={
            "id": f"{a.id}+{b.id}",
            "name": f"{a.name} {share_a:.0%} + {b.name} {share_b:.0%}",
            "age": round(share_a * a.age + share_b * b.age),
            "pitch_hz": share_a * (a.pitch_hz or 0) + share_b * (b.pitch_hz or 0),
            "quality": share_a * a.quality + share_b * b.quality,
            "timbre": tuple(dict.fromkeys(timbre)),
        }
    )
    return Candidate({a.id: share_a, b.id: share_b}, card)


def _blend(params: Mapping[str, JsonValue]) -> dict[str, float]:
    """Read the mix, scaled so that the shares add up to one."""
    raw = params.get("blend")
    shares = {k: number(raw, k, 0.0) for k in raw} if isinstance(raw, dict) else {}
    total = sum(shares.values())
    if total <= 0 or min(shares.values()) < 0:
        raise SpeechError(f"This Kokoro voice has no usable blend: {raw!r}")
    return {name: share / total for name, share in shares.items()}


def _dialect(blend: Mapping[str, float]) -> str:
    """Pronounce like the voice that dominates. Kokoro names start with a or b for that."""
    return "en-gb" if max(blend, key=lambda name: blend[name]).startswith("b") else "en-us"


@lru_cache(maxsize=64)
def _mixed_style(model: Any, blend: tuple[tuple[str, float], ...]) -> Samples:
    known = set(model.get_voices())
    if missing := [name for name, _ in blend if name not in known]:
        raise SpeechError(f"Kokoro has no voice called {', '.join(missing)}.")
    style = np.sum([share * model.get_voice_style(name) for name, share in blend], axis=0)
    return np.asarray(style, dtype=np.float32)
