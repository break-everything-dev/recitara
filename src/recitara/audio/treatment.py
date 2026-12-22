"""Everything we may do to the substance of a voice, applied in one pass.

``shaping`` and ``effects`` both describe what they want as a ``Treatment``. Combining
first and processing once is quicker and kinder to the sound than one pass per effect.
"""

import zlib
from dataclasses import dataclass, replace

import numpy as np

from recitara.audio.levels import Floats, compress, from_db
from recitara.audio.psola import Contour, Prosody, reshape
from recitara.audio.tone import shelf
from recitara.audio.whisper import breath_noise
from recitara.domain.clip import AudioClip, Samples

_TREMOR_SEMITONES = 0.7
_TREMOR_GAIN_DB = 1.8
_BEND_S = 1.4
"""How far into the clip a raised or lowered start or end reaches."""
_CHEST_HZ = 350.0
_PRESENCE_HZ = 1200.0


@dataclass(frozen=True, slots=True)
class Treatment:
    """Changes to a voice; the default is no change."""

    pitch_semitones: float = 0.0
    formant_semitones: float = 0.0
    start_semitones: float = 0.0
    end_semitones: float = 0.0
    """Extra pitch at the very start and end, easing off towards the middle."""
    tempo: float = 1.0
    pitch_range: float = 1.0
    roughness: float = 0.0
    breathiness: float = 0.0
    tremor: float = 0.0
    presence_db: float = 0.0
    """Overtones relative to the chest: what changes most when somebody raises their voice."""
    compression: float = 1.0

    def combine(self, other: "Treatment") -> "Treatment":
        """Return both at once."""
        return Treatment(
            pitch_semitones=self.pitch_semitones + other.pitch_semitones,
            formant_semitones=self.formant_semitones + other.formant_semitones,
            start_semitones=self.start_semitones + other.start_semitones,
            end_semitones=self.end_semitones + other.end_semitones,
            tempo=self.tempo * other.tempo,
            pitch_range=self.pitch_range * other.pitch_range,
            roughness=min(1.0, self.roughness + other.roughness),
            breathiness=min(1.0, self.breathiness + other.breathiness),
            tremor=min(1.0, self.tremor + other.tremor),
            presence_db=self.presence_db + other.presence_db,
            compression=self.compression * other.compression,
        )

    def scaled(self, amount: float) -> "Treatment":
        """Return a share of it: 0 is nothing, 1 is all."""
        return Treatment(
            pitch_semitones=self.pitch_semitones * amount,
            formant_semitones=self.formant_semitones * amount,
            start_semitones=self.start_semitones * amount,
            end_semitones=self.end_semitones * amount,
            tempo=self.tempo**amount,
            pitch_range=self.pitch_range**amount,
            roughness=self.roughness * amount,
            breathiness=self.breathiness * amount,
            tremor=self.tremor * amount,
            presence_db=self.presence_db * amount,
            compression=self.compression**amount,
        )

    def without_melody(self) -> "Treatment":
        """Drop what makes no sense for a voice without vocal folds."""
        return replace(
            self,
            pitch_semitones=0.0,
            start_semitones=0.0,
            end_semitones=0.0,
            pitch_range=1.0,
            roughness=0.0,
            tremor=0.0,
        )


def treat(clip: AudioClip, treatment: Treatment) -> AudioClip:
    """Apply ``treatment`` to a mono clip. The same clip always gives the same result."""
    if treatment == Treatment() or len(clip.samples) == 0:
        return clip
    seed = seed_of(clip)
    rate = clip.sample_rate
    wobble = _Wobble(clip.duration_s, seed)
    shaped = reshape(
        clip,
        Prosody(
            pitch_semitones=treatment.pitch_semitones,
            formant_semitones=treatment.formant_semitones,
            tempo=treatment.tempo,
            pitch_range=treatment.pitch_range,
            jitter=0.035 * treatment.roughness,
            subharmonic=0.4 * treatment.roughness,
            wobble=_melody(clip.duration_s, treatment, wobble),
        ),
        seed=seed,
    )
    samples = shaped.samples
    if treatment.tremor:
        times = np.arange(len(samples)) / rate * treatment.tempo
        samples = _scaled(samples, wobble.gain(times, treatment.tremor))
    if treatment.breathiness:
        level = from_db(-22.0 + 18.0 * treatment.breathiness)
        voice = shelf(samples, rate, 2500.0, -4.0 * treatment.breathiness, "high")
        samples = voice + level * breath_noise(samples, rate, seed)
    if treatment.presence_db:
        samples = shelf(samples, rate, _PRESENCE_HZ, treatment.presence_db, "high")
        samples = shelf(samples, rate, _CHEST_HZ, -0.4 * treatment.presence_db, "low")
    return AudioClip(compress(samples, rate, ratio=treatment.compression), rate)


def _melody(duration_s: float, treatment: Treatment, wobble: "_Wobble") -> Contour | None:
    """Return the pitch factor over time, or ``None`` if the melody stays as it is."""
    start, end = treatment.start_semitones, treatment.end_semitones
    if not (start or end or treatment.tremor):
        return None
    reach = min(_BEND_S, 0.45 * duration_s)

    def factor(times: Floats) -> Floats:
        semitones = _TREMOR_SEMITONES * treatment.tremor * wobble.at(times)
        semitones += start * _eased(1 - times / reach) + end * _eased(
            1 - (duration_s - times) / reach
        )
        return np.asarray(2 ** (semitones / 12))

    return factor


def _eased(height: Floats) -> Floats:
    height = np.clip(height, 0.0, 1.0)
    return np.asarray(height * height * (3 - 2 * height))


def seed_of(clip: AudioClip) -> int:
    """Return a number that depends only on the sound itself."""
    return zlib.crc32(clip.samples.tobytes())


class _Wobble:
    """The slow, irregular shake of an old or a frightened voice."""

    def __init__(self, duration_s: float, seed: int) -> None:
        random = np.random.default_rng(seed)
        self._times = np.arange(0.0, duration_s + 0.1, 0.01)
        rate = 5.2 + 0.9 * _drift(random, len(self._times))
        depth = 0.75 + 0.35 * _drift(random, len(self._times))
        self._curve = depth * np.sin(2 * np.pi * np.cumsum(rate) * 0.01)

    def gain(self, times: Floats, amount: float) -> Floats:
        # The level lags the pitch a little, as it does in real tremor.
        return np.asarray(10 ** (_TREMOR_GAIN_DB * amount * self.at(times - 0.03) / 20))

    def at(self, times: Floats) -> Floats:
        return np.asarray(np.interp(times, self._times, self._curve))


def _drift(random: np.random.Generator, count: int) -> Floats:
    """Return a slow random curve between about -1 and 1."""
    knots = random.uniform(-1, 1, count // 25 + 2)
    return np.asarray(np.interp(np.arange(count) / 25, np.arange(len(knots)), knots))


def _scaled(samples: Samples, gain: Floats) -> Samples:
    return np.asarray(samples * gain, dtype=np.float32)
