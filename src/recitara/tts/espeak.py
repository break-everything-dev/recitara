"""eSpeak NG: a formant synthesiser. Robotic, but instant and everywhere.

Being rule-based, it can be told to be anyone: pitch, throat and accent are parameters,
so every character gets a voice of its own with hardly any signal processing afterwards.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from recitara.domain.clip import AudioClip
from recitara.domain.delivery import Loudness
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineStatus, EngineTier
from recitara.domain.languages import primary
from recitara.domain.voice import EngineVoice, Gender, Timbre, VoiceCard, VoiceDesign
from recitara.ports import SpeechRequest
from recitara.pronunciation.notations import espeak_input
from recitara.pronunciation.sounds import parse
from recitara.tts.base import CastFromCards, number
from recitara.tts.clips import SpeechError
from recitara.tts.foretelling import from_espeak
from recitara.tts.marked import MarkedText
from recitara.tts.matching import Candidate, HeardVoice
from recitara.tts.programs import Command, print_about, program_status, speak_to_file
from recitara.tts.residual import shaping_for, target_pitch_hz

_WORDS_PER_MINUTE = 165
_AMPLITUDE = {
    Loudness.WHISPER: 90,
    Loudness.SOFT: 70,
    Loudness.NORMAL: 100,
    Loudness.LOUD: 130,
    Loudness.SHOUT: 160,
}
# British is plain "en": with "en-gb", version 1.51 silently ignores the variant.
_ACCENTS = {"en-GB": "en", "en-US": "en-us", "en-GB (Scottish)": "en-gb-scotland"}
_READS = (
    "en", "bg", "ca", "cs", "cy", "da", "de", "el", "eo", "es", "et", "fi", "fr", "ga", "hr",
    "hu", "is", "it", "la", "lt", "lv", "nb", "nl", "no", "pl", "pt", "ro", "ru", "sk", "sl",
    "sr", "sv", "tr", "uk",
)  # fmt: skip
"""Only alphabets: it spells out Japanese and Chinese characters."""
_CODES = {"no": "nb"}
_STEPS_PER_OCTAVE = 70
"""Measured: this many steps of the pitch setting double the pitch, around the middle."""
_PITCH_LIMITS = (0.72, 1.6)
"""How far, as a factor, the setting can move a variant from its own pitch."""


@dataclass(frozen=True, slots=True)
class _Variant:
    """A throat: one of eSpeak's voice variants, with its measured pitch at setting 50."""

    name: str
    gender: Gender
    age: int
    pitch_hz: float
    timbre: tuple[Timbre, ...] = ()


_F, _M = Gender.FEMALE, Gender.MALE
_VARIANTS = (
    _Variant("f3", _F, 30, 198, (Timbre.CRISP,)),
    _Variant("m3", _M, 35, 105, (Timbre.CRISP,)),
    _Variant("f2", _F, 38, 191, (Timbre.WARM,)),
    _Variant("m7", _M, 40, 107, (Timbre.WARM, Timbre.SMOOTH)),
    _Variant("f1", _F, 45, 179),
    _Variant("m1", _M, 45, 94, (Timbre.DARK,)),
    _Variant("f4", _F, 50, 177, (Timbre.DARK,)),
    _Variant("m2", _M, 28, 100, (Timbre.BRIGHT,)),
    _Variant("f5", _F, 25, 203, (Timbre.BRIGHT,)),
    _Variant("m4", _M, 50, 94, (Timbre.HOLLOW,)),
    _Variant("steph", _F, 35, 184, (Timbre.DARK, Timbre.SOFT)),
    _Variant("m8", _M, 48, 86, (Timbre.BOOMING, Timbre.DARK)),
    _Variant("linda", _F, 22, 228, (Timbre.BRIGHT, Timbre.THIN)),
    _Variant("john", _M, 25, 102, (Timbre.THIN, Timbre.NASAL)),
    _Variant("Annie", _F, 14, 236, (Timbre.BRIGHT,)),
    _Variant("belinda", _F, 18, 228, (Timbre.SMOOTH,)),
    _Variant("paul", _M, 55, 85, (Timbre.BOOMING,)),
    _Variant("david", _M, 58, 76, (Timbre.DARK, Timbre.CREAKY)),
    _Variant("grandma", _F, 72, 202, (Timbre.CREAKY,)),
    _Variant("grandpa", _M, 74, 105, (Timbre.CREAKY,)),
)


class EspeakEngine(CastFromCards):
    """Runs the ``espeak-ng`` program."""

    info = EngineInfo(
        id="espeak",
        name="eSpeak NG",
        tier=EngineTier.CLASSIC,
        summary="Instant and tiny, with endless voices, but unmistakably a machine.",
        licence="GPL-3.0 program, run separately. Finished audio may be sold.",
        homepage="https://github.com/espeak-ng/espeak-ng",
        capabilities=EngineCapabilities(
            loudness=True,
            pace=True,
            deterministic=True,
            phonemes=True,
            languages=_READS,
            max_chars=2000,
            parallel_requests=2,
        ),
        download_mb=5,
        realtime_factor=0.005,
        tested=True,
        automatic=True,
        recommended_for="Checking a script by ear in seconds, on any computer at all.",
    )

    def status(self) -> EngineStatus:
        """Look for the program."""
        return program_status(
            "espeak-ng",
            package="espeak-ng",
            elsewhere="Install eSpeak NG: brew install espeak-ng on macOS, or the installer "
            "from https://github.com/espeak-ng/espeak-ng/releases on Windows",
        )

    def foretell(self, words: Sequence[str]) -> Mapping[str, str]:
        """Ask the program for its phonemes, one word in a paragraph."""
        if not words or not self.status().available:
            return {}
        printed = print_about(
            self.info.name,
            "\n\n".join(words) + "\n",
            lambda script: Command(["espeak-ng", "-v", "en-us", "-q", "--ipa", "-f", str(script)]),
        )
        lines = printed.strip().splitlines()
        return from_espeak(dict(zip(words, lines, strict=True))) if len(lines) == len(words) else {}

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        """Every variant in every accent."""
        if not self.info.capabilities.speaks(language):
            return []
        return [_card(variant, accent) for variant in _VARIANTS for accent in _ACCENTS]

    def _candidates(self, design: VoiceDesign) -> list[Candidate]:
        """Offer each variant at the wanted pitch, or as near to it as it can get."""
        low, high = _PITCH_LIMITS
        candidates = []
        for variant in _VARIANTS:
            factor = target_pitch_hz(design, variant.gender) / variant.pitch_hz
            reached = {"pitch_hz": variant.pitch_hz * min(high, max(low, factor))}
            candidates += [
                Candidate({variant.name: 1.0}, _card(variant, accent).model_copy(update=reached))
                for accent in _ACCENTS
            ]
        return candidates

    def _heard(self, voice: EngineVoice) -> HeardVoice:
        name = str(voice.params.get("variant"))
        own = next((variant.pitch_hz for variant in _VARIANTS if variant.name == name), None)
        octaves = (number(voice.params, "pitch", 50) - 50) / _STEPS_PER_OCTAVE
        return HeardVoice({name: 1.0}, own * 2**octaves if own else None)

    def _engine_voice(self, match: Candidate, design: VoiceDesign) -> EngineVoice:
        accent, name = match.card.id.split("+")
        own = next(variant.pitch_hz for variant in _VARIANTS if variant.name == name)
        octaves = math.log2((match.card.pitch_hz or own) / own)
        return EngineVoice(
            engine=self.info.id,
            params={
                "voice": accent,
                "variant": name,
                "pitch": round(50 + _STEPS_PER_OCTAVE * octaves),
                "words_per_minute": round(_WORDS_PER_MINUTE * design.pace.value),
            },
            shaping=shaping_for(design, match.card, native_pitch=True),
            label=match.card.name,
        )

    def _with_sounds(self, line: MarkedText, request: SpeechRequest) -> str:
        """Double square brackets switch eSpeak to phoneme input, so none may come from the page."""
        return super()._with_sounds(line.between(lambda t: t.replace("[[", "[ [")), request)

    def _phonemes(self, ipa: str, request: SpeechRequest) -> str:
        if primary(request.language) != "en":
            return ""  # The names of its phonemes differ from language to language.
        british = request.voice.params.get("voice") != "en-us"
        return f"[[{espeak_input(parse(ipa), british=british)}]]"

    def _speak(self, text: str, request: SpeechRequest) -> AudioClip:
        params, delivery = request.voice.params, request.delivery
        accent, variant = self._accent_and_variant(request)
        if delivery.loudness is Loudness.WHISPER:
            female = any(v.name == variant and v.gender is _F for v in _VARIANTS)
            variant = "whisperf" if female else "whisper"
        speed = number(params, "words_per_minute", _WORDS_PER_MINUTE) * delivery.pace
        settings = {
            "-v": f"{accent}+{variant}",
            "-p": round(min(99, max(0, number(params, "pitch", 50)))),
            "-s": round(max(80, speed)),
            "-a": _AMPLITUDE[delivery.loudness],
            "-b": 1,  # the text is UTF-8
        }
        options = [str(item) for pair in settings.items() for item in pair]
        return speak_to_file(
            self.info.name,
            text,
            lambda script, sound: Command(
                ["espeak-ng", *options, "-f", str(script), "-w", str(sound)]
            ),
        )

    def _accent_and_variant(self, request: SpeechRequest) -> tuple[str, str]:
        """Return who speaks, checked, since a cast can come from a stranger.

        Any throat can speak any language, so a book in German is read by the same cast with
        German rules of pronunciation instead of an English accent.
        """
        accent, variant = (str(request.voice.params.get(key)) for key in ("voice", "variant"))
        if accent not in _ACCENTS.values() or variant not in {v.name for v in _VARIANTS}:
            raise SpeechError(f"eSpeak has no voice {accent}+{variant}. Cast the character again.")
        language = primary(request.language)
        return (accent if language == "en" else _CODES.get(language, language)), variant


def _card(variant: _Variant, accent: str) -> VoiceCard:
    return VoiceCard(
        id=f"{_ACCENTS[accent]}+{variant.name}",
        name=f"{variant.name} ({accent})",
        gender=variant.gender,
        age=variant.age,
        accent=accent,
        pitch_hz=variant.pitch_hz,
        timbre=variant.timbre,
        quality=0.2,
    )
