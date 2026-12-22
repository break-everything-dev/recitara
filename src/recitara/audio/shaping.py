"""Turns one voice into another: higher, smaller, slower, older, hoarser."""

from recitara.audio.treatment import Treatment, treat
from recitara.domain.clip import AudioClip
from recitara.domain.voice import VoiceShaping


def apply_shaping(clip: AudioClip, shaping: VoiceShaping) -> AudioClip:
    """Return the mono ``clip`` with ``shaping`` applied; untouched if that is neutral."""
    return treat(
        clip,
        Treatment(
            pitch_semitones=shaping.pitch_semitones,
            formant_semitones=shaping.formant_semitones,
            tempo=shaping.tempo,
            roughness=shaping.roughness,
            breathiness=shaping.breathiness,
            tremor=shaping.tremor,
        ),
    )
