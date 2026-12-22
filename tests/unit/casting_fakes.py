"""A speech engine that casts from five base voices, like Kokoro but without the model."""

from collections.abc import Sequence

from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineStatus, EngineTier
from recitara.domain.voice import EngineVoice, Gender, VoiceCard, VoiceDesign, VoiceShaping
from recitara.ports import SpeechRequest

WOMEN = ("alma", "bess", "cora", "dora", "edna", "faye")
MEN = ("abel", "bert", "carl", "dirk", "emil", "fred")


class BlendingEngine:
    """Takes the first free voice of the right gender, and blends it with the next."""

    info = EngineInfo(
        id="fake",
        name="Fake",
        tier=EngineTier.LOCAL,
        summary="",
        licence="",
        capabilities=EngineCapabilities(voice_blending=True),
    )

    def __init__(self) -> None:
        self.asked_for: list[int] = []
        """Ages of the designs, in the order in which they were cast."""

    def status(self) -> EngineStatus:
        return EngineStatus(available=True)

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        return ()

    def cast_voice(
        self, design: VoiceDesign, *, taken: Sequence[EngineVoice] = (), seed: int = 0
    ) -> EngineVoice:
        self.asked_for.append(design.age.value)
        names = MEN if design.gender.value is Gender.MALE else WOMEN
        start = seed % len(names)
        for offset in range(len(names)):
            main = names[(start + offset) % len(names)]
            voice = self._voice(main, names[(start + offset + 1) % len(names)], design.age.value)
            if all(_main(voice) != _main(other) for other in taken):
                return voice
        return voice

    def _voice(self, main: str, second: str, age: int) -> EngineVoice:
        return EngineVoice(
            engine="fake",
            params={"blend": {main: 0.7, second: 0.3}},
            shaping=VoiceShaping(formant_semitones=(35 - age) / 10),
            label=main,
        )

    def synthesise(self, request: SpeechRequest) -> AudioClip:
        raise NotImplementedError

    def close(self) -> None:
        pass


def _main(voice: EngineVoice) -> str:
    blend = voice.params["blend"]
    assert isinstance(blend, dict)
    return max(blend, key=lambda name: float(str(blend[name])))
