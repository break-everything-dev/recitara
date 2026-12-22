"""Performs a direction that the speech engine cannot follow itself.

The rule throughout: do what a listener will believe, and leave the voice alone where we
would only produce a caricature. Laughter and coughs, for example, are not synthesised.
"""

from dataclasses import dataclass, replace

from recitara.audio.breaths import Breath, add_breaths
from recitara.audio.tone import low_pass, shelf
from recitara.audio.treatment import Treatment, seed_of, treat
from recitara.domain.clip import AudioClip
from recitara.domain.delivery import Delivery, Emotion, Loudness, Vocalisation
from recitara.domain.engine import EngineCapabilities

_EMOTIONS = {
    # At full intensity. Small on purpose: too little sounds restrained, too much false.
    Emotion.HAPPY: Treatment(pitch_semitones=0.8, tempo=1.05, pitch_range=1.2, presence_db=1.5),
    Emotion.SAD: Treatment(pitch_semitones=-0.6, tempo=0.9, pitch_range=0.75, presence_db=-2.0),
    Emotion.ANGRY: Treatment(
        pitch_semitones=0.6, tempo=1.06, pitch_range=1.1, presence_db=2.5, compression=1.3
    ),
    Emotion.AFRAID: Treatment(
        pitch_semitones=1.0, tempo=1.07, pitch_range=1.05, breathiness=0.1, tremor=0.12
    ),
    Emotion.SURPRISED: Treatment(pitch_semitones=0.8, pitch_range=1.25, presence_db=1.0),
    Emotion.DISGUSTED: Treatment(pitch_semitones=-0.4, tempo=0.96, roughness=0.1),
    Emotion.TENDER: Treatment(
        pitch_semitones=-0.2, tempo=0.95, pitch_range=0.9, breathiness=0.25, presence_db=-2.5
    ),
    Emotion.AMUSED: Treatment(pitch_semitones=0.4, pitch_range=1.18, presence_db=0.8),
    Emotion.SOLEMN: Treatment(pitch_semitones=-0.5, tempo=0.9, pitch_range=0.8),
    Emotion.TENSE: Treatment(
        pitch_semitones=0.4, tempo=1.04, pitch_range=0.9, presence_db=1.0, compression=1.3
    ),
    Emotion.PLEADING: Treatment(
        pitch_semitones=0.7, tempo=0.97, pitch_range=1.15, breathiness=0.15, tremor=0.12
    ),
    Emotion.SARCASTIC: Treatment(tempo=0.95, pitch_range=1.15),
}

_LOUDNESS = {
    # Taking the voice out by signal processing (``whisper.py``) keeps every word but sounds
    # like a machine, so a whisper is a very soft voice with some breath in it.
    Loudness.WHISPER: Treatment(
        pitch_semitones=-0.6, tempo=0.96, pitch_range=0.8, breathiness=0.4, presence_db=-4.0
    ),
    Loudness.SOFT: Treatment(
        pitch_semitones=-0.4, tempo=0.98, pitch_range=0.9, breathiness=0.25, presence_db=-4.0
    ),
    Loudness.LOUD: Treatment(
        pitch_semitones=1.0, pitch_range=1.08, presence_db=3.0, compression=1.5
    ),
    Loudness.SHOUT: Treatment(
        pitch_semitones=2.0, tempo=0.95, pitch_range=1.1, presence_db=4.5, compression=2.0
    ),
}

_VOCALISATIONS = {
    Vocalisation.PANTING: Treatment(tempo=1.05),
    Vocalisation.LAUGHING: Treatment(pitch_semitones=0.6, pitch_range=1.2, presence_db=1.0),
    Vocalisation.SOBBING: Treatment(pitch_semitones=0.6, tempo=0.95, breathiness=0.25, tremor=0.65),
    Vocalisation.SIGHING: Treatment(pitch_semitones=-0.4, tempo=0.95, pitch_range=0.9),
    Vocalisation.TREMBLING: Treatment(tremor=0.6),
    Vocalisation.YAWNING: Treatment(tempo=0.92),
    Vocalisation.COUGHING: Treatment(roughness=0.15),
    Vocalisation.HOARSE: Treatment(roughness=0.45, breathiness=0.45),
}


SLOWEST_PACE = 0.75
"""However many reasons there are to slow down, a voice keeps this much of its own pace."""

_UNCHANGED = Treatment()


@dataclass(frozen=True, slots=True)
class _Breathing:
    """The breaths around a line in one state."""

    before: tuple[Breath, ...] = ()
    after: tuple[Breath, ...] = ()


_BREATHING = {
    Vocalisation.PANTING: _Breathing(
        before=(Breath(False, 0.18, -18), Breath(True, 0.24, -14)),
        after=(Breath(False, 0.24, -16),),
    ),
    Vocalisation.SIGHING: _Breathing(
        before=(Breath(True, 0.45, -24, rest_s=0.05), Breath(False, 0.85, -17, rest_s=0.12)),
    ),
    Vocalisation.SOBBING: _Breathing(
        before=(Breath(True, 0.12, -19, rest_s=0.04), Breath(True, 0.2, -16, rest_s=0.05)),
    ),
    Vocalisation.YAWNING: _Breathing(before=(Breath(True, 0.9, -20, rest_s=0.1),)),
}


def apply_delivery(
    clip: AudioClip,
    delivery: Delivery,
    capabilities: EngineCapabilities,
    *,
    voice: Treatment = _UNCHANGED,
) -> AudioClip:
    """Return the mono ``clip`` spoken as directed, doing only what the engine could not.

    ``voice`` is applied in the same pass: every pass costs a little clarity.
    """
    states = () if capabilities.vocalisations else tuple(dict.fromkeys(delivery.vocalisations))
    out = treat(clip, voice.combine(_treatment(delivery, capabilities, states)))
    for state in states:
        breathing = _BREATHING.get(state)
        if breathing is not None:
            out = add_breaths(
                out, before=breathing.before, after=breathing.after, seed=seed_of(clip)
            )
    if Vocalisation.MUFFLED in states:
        out = _behind_a_door(out)
    return out


def _treatment(
    delivery: Delivery, capabilities: EngineCapabilities, states: tuple[Vocalisation, ...]
) -> Treatment:
    treatment = Treatment()
    if not capabilities.emotion and delivery.emotion in _EMOTIONS:
        treatment = treatment.combine(_EMOTIONS[delivery.emotion].scaled(delivery.intensity))
    if not capabilities.loudness and delivery.loudness in _LOUDNESS:
        treatment = treatment.combine(_LOUDNESS[delivery.loudness])
    for state in states:
        treatment = treatment.combine(_VOCALISATIONS.get(state, Treatment()))
    # Sad, solemn, soft and slow together would come to a standstill.
    pace = max(delivery.pace * treatment.tempo, min(SLOWEST_PACE, delivery.pace))
    return replace(treatment, tempo=pace / delivery.pace if capabilities.pace else pace)


def _behind_a_door(clip: AudioClip) -> AudioClip:
    """Wood lets the low notes through and swallows the consonants, but not all of them."""
    dull = low_pass(clip.samples, clip.sample_rate, 1100.0, order=1)
    return AudioClip(shelf(dull, clip.sample_rate, 220.0, 3.0, "low"), clip.sample_rate)
