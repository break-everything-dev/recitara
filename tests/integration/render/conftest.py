"""A small studio without models: a voice made of vowels and sounds made of tones.

The voice stays below 4 kHz and the background is a tone at 6 kHz, so a test can take the
finished file apart again and measure both.
"""

import re
import sys
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pytest

from recitara import casting, speechtext, validation
from recitara.domain.cast import Cast
from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineStatus, EngineTier
from recitara.domain.report import AudibilityCheck, ClipReport, TranscriptCheck, Verdict
from recitara.domain.settings import ValidationSettings
from recitara.domain.voice import EngineVoice, VoiceCard, VoiceDesign
from recitara.ports import HeardWord, RecitaraError, Recogniser, SoundAsset, SpeechRequest

UNIT = Path(__file__).parents[2] / "unit"
sys.path[:0] = [str(UNIT / "audio"), str(UNIT / "render")]

from synthetic_voice import RATE, vowel  # noqa: E402

PITCH = {"narrator": 110.0, "ann": 210.0, "bob": 140.0}


class VowelEngine:
    """Says one short vowel per word, and can be told to fail or to mumble."""

    def __init__(self, **capabilities: object) -> None:
        self.capabilities = EngineCapabilities.model_validate({"pace": True, **capabilities})
        self.requests: list[SpeechRequest] = []
        self.refuses: set[str] = set()
        """Words it will not say."""
        self.mumbles: dict[str, int] = {}
        """Text and how many times it goes wrong before it goes right."""

    @property
    def info(self) -> EngineInfo:
        return EngineInfo(
            id="vowels",
            name="Vowels",
            tier=EngineTier.CLASSIC,
            summary="",
            licence="",
            capabilities=self.capabilities,
        )

    def status(self) -> EngineStatus:
        return EngineStatus(available=True)

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        return ()

    def cast_voice(
        self, design: VoiceDesign, *, taken: Sequence[EngineVoice] = (), seed: int = 0
    ) -> EngineVoice:
        raise NotImplementedError

    def close(self) -> None:
        pass

    def synthesise(self, request: SpeechRequest) -> AudioClip:
        self.requests.append(request)
        if any(word in request.text for word in self.refuses):
            raise RecitaraError("The service declined.")
        pitch = PITCH[str(request.voice.params["who"])]
        level = 1.0
        if self.mumbles.get(request.text, 0) > 0:
            self.mumbles[request.text] -= 1
            level = 0.02  # the check below takes this for mumbling
        quiet = np.zeros(round(0.35 * RATE), dtype=np.float32)
        words = [
            vowel(0.16 + 0.02 * len(word), pitch * (1 + 0.05 * (i % 3))).samples[::2]
            for i, word in enumerate(request.text.split())
        ]
        return AudioClip(np.concatenate([quiet, *words, quiet]) * np.float32(level), RATE // 2)


class EveryWordRecogniser:
    """Hears the words it is told to expect, evenly spread. Remembers how often it listened."""

    name = "test:perfect"

    def __init__(self) -> None:
        self.expected: list[str] = []
        self.calls = 0

    def transcribe(self, clip: AudioClip, *, language: str = "en") -> Sequence[HeardWord]:
        self.calls += 1
        step = clip.duration_s / max(1, len(self.expected))
        return [HeardWord(w, i * step, (i + 1) * step) for i, w in enumerate(self.expected)]


class ToneLibrary:
    """Knows rain and wind (steady tones) and thunder (a burst that dies away)."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, bool]] = []

    def find(self, description: str, *, loop: bool, seed: int = 0) -> SoundAsset | None:
        self.asked.append((description, loop))
        t = np.arange(8 * RATE) / RATE
        tone = 0.2 * np.sin(2 * np.pi * 6000 * t)
        for name in ("rain", "wind"):
            if name in description:
                return self._asset(name, tone, loopable=True)
        if "thunder" in description:
            return self._asset("thunder", tone[: 3 * RATE] * np.exp(-t[: 3 * RATE]), loopable=False)
        return None

    @staticmethod
    def _asset(name: str, sound: np.ndarray, *, loopable: bool) -> SoundAsset:
        both = np.stack([sound, sound], axis=1).astype(np.float32)
        clip = AudioClip(both, RATE)
        return SoundAsset(name, name.title(), clip, loopable, "CC0", "A. Tester", "https://x.test")


def _check(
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
    good = float(np.abs(clip.samples).max(initial=0)) > 0.05
    if recogniser is not None:
        getattr(recogniser, "_recogniser", recogniser).expected = expected.split()
        recogniser.transcribe(clip, language=language)
    return ClipReport(
        utterance_id=utterance_id,
        segment_ids=segment_ids,
        speaker=speaker,
        expected=expected,
        audibility=AudibilityCheck(
            verdict=Verdict.PASS, loudness_db=-20, peak_db=-6, clipped_share=0, silent_share=0
        ),
        transcript=TranscriptCheck(
            verdict=Verdict.PASS if good else Verdict.FAIL, match=1.0 if good else 0.4
        ),
    )


def _voice_for(
    cast: Cast, character_id: str, engine_id: str, *, chapter: int, paragraph: int
) -> EngineVoice:
    return EngineVoice(engine=engine_id, params={"who": character_id})


@pytest.fixture(autouse=True)
def neighbours(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stand-ins for the packages next door, which have their own tests."""

    def to_spoken(text: str, *, language: str = "en", lexicon: object = None) -> str:
        return " ".join(re.sub(r"[“”*]", "", text).split())

    def to_words(text: str, *, language: str = "en") -> list[str]:
        return re.findall(r"[a-z’]+", text.lower())

    monkeypatch.setattr(speechtext, "to_spoken", to_spoken)
    monkeypatch.setattr(speechtext, "to_words", to_words)
    monkeypatch.setattr(casting, "voice_for", _voice_for)
    monkeypatch.setattr(validation, "check_clip", _check)


@pytest.fixture
def engine() -> VowelEngine:
    return VowelEngine()


@pytest.fixture
def library() -> ToneLibrary:
    return ToneLibrary()


@pytest.fixture
def recogniser() -> EveryWordRecogniser:
    return EveryWordRecogniser()
