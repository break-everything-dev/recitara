"""Turns one voice into another: higher, smaller, slower, older, hoarser."""

from recitara.audio.treatment import Treatment, treat
from recitara.domain.clip import AudioClip
from recitara.domain.voice import VoiceShaping


def treatment_for(shaping: VoiceShaping) -> Treatment:
    """Return what has to be done to a recording to give it this shape."""
    return Treatment(
        pitch_semitones=shaping.pitch_semitones,
        formant_semitones=shaping.formant_semitones,
        tempo=shaping.tempo,
        roughness=shaping.roughness,
        breathiness=shaping.breathiness,
        tremor=shaping.tremor,
    )


def apply_shaping(clip: AudioClip, shaping: VoiceShaping) -> AudioClip:
    """Return the mono ``clip`` with ``shaping`` applied; untouched if that is neutral."""
    return treat(clip, treatment_for(shaping))
