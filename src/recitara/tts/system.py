"""The voices that come with macOS and Windows. Nothing to install."""

import json
import math
import re
import sys
from collections.abc import Sequence
from functools import cache
from pathlib import Path

from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineCapabilities, EngineInfo, EngineStatus, EngineTier
from recitara.domain.voice import EngineVoice, Gender, VoiceCard, VoiceDesign
from recitara.ports import SpeechRequest
from recitara.tts.base import CastFromCards, number
from recitara.tts.matching import Candidate
from recitara.tts.programs import run_program, speak_to_file
from recitara.tts.residual import shaping_for

_WORDS_PER_MINUTE = 170
# macOS does not say who its voices are, so the common English ones are listed here.
_MAC_MEN = {"Alex", "Aaron", "Arthur", "Daniel", "Eddy", "Evan", "Fred", "Gordon", "Lee", "Nathan",
            "Oliver", "Ralph", "Reed", "Rishi", "Rocko", "Tom"}  # fmt: skip
_MAC_OLD = {"Grandma", "Grandpa", "Fred", "Ralph"}
_MAC_YOUNG = {"Junior": 10}
_MAC_LINE = re.compile(r"^(?P<name>.+?)\s+(?P<language>[a-z]{2})[_-](?P<region>[A-Z]{2})\s+#")

_LIST_VOICES = """
Add-Type -AssemblyName System.Speech
$voices = (New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices()
ConvertTo-Json @($voices | ForEach-Object { $_.VoiceInfo } |
  Select-Object Name, @{n='Gender';e={"$($_.Gender)"}}, @{n='Culture';e={"$($_.Culture)"}})
"""
_SPEAK = """
Add-Type -AssemblyName System.Speech
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
$speaker.SelectVoice('{voice}')
$speaker.Rate = {rate}
$speaker.SetOutputToWaveFile('{sound}')
$speaker.Speak([IO.File]::ReadAllText('{script}', [Text.Encoding]::UTF8))
$speaker.Dispose()
"""


class SystemEngine(CastFromCards):
    """``say`` on macOS, the speech API on Windows."""

    info = EngineInfo(
        id="system",
        name="Built-in voices",
        tier=EngineTier.CLASSIC,
        summary="Whatever your Mac or Windows PC speaks with. Quality varies by system.",
        licence="Part of the operating system; its terms decide about selling audio.",
        capabilities=EngineCapabilities(pace=True, max_chars=1500),
        recommended_for="A first listen on macOS or Windows without installing anything.",
    )

    def status(self) -> EngineStatus:
        """Only these two systems come with a voice we can use."""
        if sys.platform in ("darwin", "win32"):
            return EngineStatus(available=True)
        return EngineStatus(
            available=False,
            reason="Only macOS and Windows come with voices.",
            fix="recitara engines install kokoro",
        )

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        """The voices installed for ``language``."""
        if not self.status().available:
            return []
        cards = _mac_voices() if sys.platform == "darwin" else _windows_voices()
        return [card for card in cards if card.accent.startswith(language[:2])]

    def _engine_voice(self, match: Candidate, design: VoiceDesign) -> EngineVoice:
        return EngineVoice(
            engine=self.info.id,
            params={"voice": match.card.id, "speed": round(design.pace.value, 3)},
            shaping=shaping_for(design, match.card),
            label=match.card.name,
        )

    def _speak(self, text: str, request: SpeechRequest) -> AudioClip:
        voice = str(request.voice.params.get("voice", ""))
        speed = number(request.voice.params, "speed", 1.0) * request.delivery.pace

        def on_mac(script: Path, sound: Path) -> list[str]:
            rate = str(round(_WORDS_PER_MINUTE * speed))
            form = "--data-format=LEI16@22050"
            return ["say", "-v", voice, "-r", rate, "-f", str(script), "-o", str(sound), form]

        def on_windows(script: Path, sound: Path) -> list[str]:
            # Rate runs from -10 (a third of the speed) to 10 (three times the speed).
            rate = max(-10, min(10, round(10 * math.log(speed, 3))))
            quoted = {
                name: str(value).replace("'", "''")
                for name, value in {"voice": voice, "sound": sound, "script": script}.items()
            }
            return _powershell(_SPEAK.format(rate=rate, **quoted))

        command = on_mac if sys.platform == "darwin" else on_windows
        return speak_to_file(self.info.name, text, command)


def _powershell(script: str) -> list[str]:
    return ["powershell", "-NoProfile", "-NonInteractive", "-Command", script]


@cache
def _mac_voices() -> list[VoiceCard]:
    return parse_mac_voices(run_program("macOS speech", ["say", "-v", "?"]))


def parse_mac_voices(listing: str) -> list[VoiceCard]:
    """Read the output of ``say -v ?``, e.g. ``Daniel   en_GB    # Hello!``."""
    cards = []
    for match in filter(None, map(_MAC_LINE.match, listing.splitlines())):
        name = match["name"].strip()
        plain = name.split(" (")[0]
        cards.append(
            VoiceCard(
                id=name,
                name=name,
                gender=Gender.MALE if plain in _MAC_MEN | {"Grandpa", "Junior"} else Gender.FEMALE,
                age=_MAC_YOUNG.get(plain, 70 if plain in _MAC_OLD else 35),
                accent=f"{match['language']}-{match['region']}",
                quality=0.6 if "Enhanced" in name or "Premium" in name else 0.4,
            )
        )
    return sorted(cards, key=lambda card: -card.quality)


@cache
def _windows_voices() -> list[VoiceCard]:
    listing = run_program("Windows speech", _powershell(_LIST_VOICES))
    return [
        VoiceCard(
            id=entry["Name"],
            name=entry["Name"],
            gender=Gender.MALE if entry["Gender"] == "Male" else Gender.FEMALE,
            age=35,
            accent=entry["Culture"],
            quality=0.4,
        )
        for entry in json.loads(listing or "[]")
    ]
