"""Kokoro 82M: small, warm and accurate. The default engine.

A Kokoro voice is a table of style vectors, and vectors can be averaged. A character gets
a mix of two voices, which gives a large cast from a few good readers.
"""

import logging
import random
import re
from collections.abc import Mapping, Sequence
from functools import lru_cache
from itertools import combinations

import numpy as np
from pydantic import JsonValue

from recitara.domain.clip import AudioClip, Samples
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineTier
from recitara.domain.voice import EngineVoice, VoiceCard, VoiceDesign
from recitara.ports import SpeechRequest
from recitara.pronunciation.notations import espeak_ipa
from recitara.pronunciation.sounds import parse
from recitara.tts.base import CastFromCards, number
from recitara.tts.clips import SpeechError, to_clip
from recitara.tts.downloads import DownloadedEngine, ModelFile
from recitara.tts.foretelling import from_espeak
from recitara.tts.kokoro_model import SAMPLE_RATE, KokoroModel, cut_out
from recitara.tts.letters import respell_foreign_letters
from recitara.tts.marked import fenced, without_fences
from recitara.tts.matching import Candidate
from recitara.tts.memory import give_back
from recitara.tts.residual import shaping_for
from recitara.tts.text import with_ending
from recitara.tts.voicedata import MeasuredVoice, load_voices

_RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
_MODEL = ModelFile(
    "kokoro-v1.0-timed.onnx",
    "https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX-timestamped/resolve/"
    "dd4401a9add81ac692d20e240d22ec9dda82cc29/onnx/model.onnx",
    "651ea8291843a92276a4a003581a215cb07d15e47dde6fcfb1b768f9a1682054",
)
"""The usual network, exported so that it also tells when each phoneme is spoken."""
_VOICES = ModelFile(
    "voices-v1.0.bin",
    f"{_RELEASE}/voices-v1.0.bin",
    "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
)
_SHARES = ((0.7, 0.3), (0.3, 0.7), (0.5, 0.5))
_SHORT_LINE = 60
"""Up to this many characters, a line is spoken together with its neighbours and cut out. Alone,
"said he," drags along like an announcement, and a single word grows sounds of its own:
"Stop!" was heard as "Stop it"."""
_NEIGHBOURS = 60
"""Characters spoken before and after a short line."""
_MELODY_FROM = 128
"""The second half of a style vector governs melody and rhythm, the first the sound."""
_BORROWED = 0.6
"""Share of the melody that comes from somebody else. Left alone, a voice sings every sentence
to the same tune, the surest sign of a machine; people hardly ever repeat theirs."""
_MELODISTS = {
    "f": ("af_heart", "af_kore", "af_sarah", "af_sky", "af_jessica", "bf_alice"),
    "m": ("am_michael", "am_fenrir", "am_puck", "bm_fable", "bm_lewis", "bm_daniel"),
}
_HURRY = 1.07
"""Kokoro's ordinary pace against that of people who read the same book aloud."""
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
            voice_blending=True,
            pace=True,
            deterministic=True,
            speaks_in_context=True,
            phonemes=True,
            melody_sameness=0.67,
            max_chars=400,
        ),
        download_mb=354,
        hosts=("huggingface.co", "github.com"),
        realtime_factor=0.6,
        tested=True,
        automatic=True,
        recommended_for="Most books on most computers.",
    )
    package = "kokoro_onnx"
    files = (_MODEL, _VOICES)

    def __init__(self) -> None:
        super().__init__()
        self._model: KokoroModel | None = None

    def foretell(self, words: Sequence[str]) -> Mapping[str, str]:
        """Ask the phoneme stage, which works without the network."""
        if not self.status().available:
            return {}
        from kokoro_onnx.tokenizer import Tokenizer

        logging.getLogger("phonemizer").setLevel(logging.ERROR)
        reader = Tokenizer()
        return from_espeak({word: str(reader.phonemize(word, "en-us")) for word in words})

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
        natural = _HURRY * sum(share * _pace_of(name) for name, share in match.parts.items())
        blend: dict[str, JsonValue] = dict(match.parts)
        return EngineVoice(
            engine=self.info.id,
            params={"blend": blend, "speed": round(design.pace.value / natural, 3)},
            shaping=shaping_for(design, match.card),
            label=match.card.name,
        )

    def _phonemes(self, ipa: str, request: SpeechRequest) -> str:
        british = _dialect(_blend(request.voice.params)) == "en-gb"
        return fenced(espeak_ipa(parse(ipa), british=british))

    def _speak(self, text: str, request: SpeechRequest) -> AudioClip:
        blend = _blend(request.voice.params)
        speed = number(request.voice.params, "speed", 1.0) * request.delivery.pace
        if request.seed:
            speed *= 1 + _TAKE_SPREAD * random.Random(request.seed).uniform(-1, 1)
        speed = min(2.0, max(0.5, speed))
        model, dialect = self._load(), _dialect(blend)
        style = _mixed_style(model, tuple(sorted(blend.items())))
        style = _with_borrowed_melody(model, style, blend, f"{request.seed}|{text}")
        phonemes = model.phonemes(text, dialect)
        if len(without_fences(text, lambda sounds: sounds)) <= _SHORT_LINE:
            samples = _in_context(model, phonemes, dialect, style, speed, request)
        else:
            pieces = [model.speak(p, style, speed).samples for p in model.split(phonemes)]
            samples = np.concatenate(pieces) if pieces else np.zeros(0, dtype=np.float32)
        return to_clip(samples, SAMPLE_RATE)

    def _load(self) -> KokoroModel:
        if self._model is None:
            self._require_available()
            logging.getLogger("phonemizer").setLevel(logging.ERROR)
            self._model = KokoroModel(_MODEL.path, _VOICES.path)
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
def _mixed_style(model: KokoroModel, blend: tuple[tuple[str, float], ...]) -> Samples:
    known = set(model.voices())
    if missing := [name for name, _ in blend if name not in known]:
        raise SpeechError(f"Kokoro has no voice called {', '.join(missing)}.")
    style = np.sum([share * model.style(name) for name, share in blend], axis=0)
    return np.asarray(style, dtype=np.float32)


def _with_borrowed_melody(
    model: KokoroModel, style: Samples, blend: Mapping[str, float], occasion: str
) -> Samples:
    """Vary the tune from line to line; the same line always gets the same one."""
    gender = max(blend, key=lambda name: blend[name])[1]
    donor = model.style(random.Random(occasion).choice(_MELODISTS[gender]))
    varied = style.copy()
    varied[..., _MELODY_FROM:] *= 1 - _BORROWED
    varied[..., _MELODY_FROM:] += _BORROWED * donor[..., _MELODY_FROM:]
    return varied


def _in_context(
    model: KokoroModel,
    phonemes: str,
    dialect: str,
    style: Samples,
    speed: float,
    request: SpeechRequest,
) -> Samples:
    """Say a short line between the words around it, and keep only the line."""
    before = _nearest_words(request.previous_text, at_end=True)
    after = _nearest_words(request.next_text, at_end=False)
    lead = model.phonemes(before, dialect) if before else ""
    follow = model.phonemes(after, dialect) if after else ""
    everything = " ".join(filter(None, (lead, phonemes, follow)))
    if not phonemes or not model.fits(everything):
        return model.speak(phonemes, style, speed).samples
    if everything == phonemes:  # nothing around it; at least do not draw it out
        return model.speak(phonemes, style, max(1.0, speed)).samples
    first = len(lead) + 1 if lead else 0
    return cut_out(model.speak(everything, style, speed), first, first + len(phonemes) - 1)


def _nearest_words(text: str, *, at_end: bool) -> str:
    """Return the last or first few whole words of the paragraph next to a line."""
    paragraphs = [part for part in re.split(r"\n\s*\n", text) if part.strip()]
    if not paragraphs:
        return ""
    words = paragraphs[-1 if at_end else 0].split()
    chosen: list[str] = []
    for word in reversed(words) if at_end else words:
        if sum(map(len, chosen)) + len(chosen) + len(word) > _NEIGHBOURS:
            break
        chosen.append(word)
    if at_end:
        chosen.reverse()
    # Without a mark in between, the neighbour would run into the line.
    return with_ending(respell_foreign_letters(" ".join(chosen), "en"), is_last=not at_end)
