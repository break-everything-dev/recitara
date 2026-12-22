"""Everything that is heard behind the voices: beds, swells and single events.

All levels are relative to an ordinary line of speech, so 0 dB is as loud as the voice.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np

from recitara.audio.levels import LEVEL_STEP_S, Floats, from_db, level_track, to_db
from recitara.audio.loudness import LoudnessMeter, integrated_loudness, loudest_moment
from recitara.audio.noise import crossfade_loop
from recitara.audio.resample import WORKING_RATE, resample
from recitara.domain.book import Chapter
from recitara.domain.clip import Samples
from recitara.domain.script import Scene
from recitara.domain.settings import ProductionSettings
from recitara.ports import SoundAsset, SoundLibrary
from recitara.render import curves
from recitara.render.beds import SCENE_FADE_S, Bed, lay_beds
from recitara.render.cues import Moment, matching
from recitara.render.sounds import Props
from recitara.render.timeline import Timeline

CLEARANCE_DB = 10.0
"""Speech stays at least this much louder than what goes on behind it."""
STRIKE_CLEARANCE_DB = 6.0
"""The same for a sound that is over in a moment. A clap of thunder should be one."""

_LOOP_OVERLAP_S = 1.5
_ATTACK_S = (0.3, 0.8)
_HOLD_S = 1.0
_DECAY_S = 3.0
_LONGEST_EVENT_S = 9.0
_LONGEST_LEAD_IN_S = 1.0
_FOREGROUND_S = 6.0
"""A sound that must be heard whole, like twelve strokes, has the listener's attention for
this long. Then the story goes on, and the strokes go on behind it."""
_RECEDED_DB = -10.0
_AFTER_WHOLE_S = 1.0
_EVENT_LEAD_S = 0.15
"""How long before the end of the phrase an event strikes."""
_ONSET_BELOW_PEAK_DB = 12.0


@dataclass(frozen=True, slots=True)
class Layer:
    """One background sound and how loud it is at every moment."""

    asset: SoundAsset
    samples: Samples
    """Stereo at the working rate, scaled to the loudness of an ordinary line at 0 LUFS."""
    start_s: float
    end_s: float
    loops: bool
    amplitude: Floats
    """At the moments of ``curves.times``."""


@dataclass(frozen=True, slots=True)
class Soundstage:
    """The finished background of a chapter."""

    layers: tuple[Layer, ...] = ()
    missing: tuple[str, ...] = ()
    """Descriptions for which there is no sound."""

    @property
    def needs_s(self) -> float:
        """How long the chapter has to be, so that nothing is cut that must be heard whole."""
        whole = [layer.end_s for layer in self.layers if layer.asset.whole]
        return max(whole, default=-_AFTER_WHOLE_S) + _AFTER_WHOLE_S

    @property
    def assets(self) -> tuple[SoundAsset, ...]:
        """The sounds that are used, each once."""
        return tuple({layer.asset.id: layer.asset for layer in self.layers}.values())


def build_soundstage(
    chapter: Chapter,
    scenes: Sequence[Scene],
    moments: Sequence[Moment],
    timeline: Timeline,
    sounds: SoundLibrary,
    settings: ProductionSettings,
) -> Soundstage:
    """Turn scenes and cues into layers of sound."""
    props = Props(sounds)
    at = curves.times(timeline.duration_s)
    beds = lay_beds(scenes, timeline, props, settings, at)
    strikes: list[Layer] = []
    lasting: list[Layer] = []
    for moment in moments:
        level = settings.soundscape.cue_level if moment.cue.level is None else moment.cue.level
        bed = _bed_of(chapter, scenes, beds, moment)
        if bed is None:
            asset = props.find(moment.cue.sound, loop=False, seed=settings.seed)
            if asset is None:
                continue
            bed = next(
                (b for b in beds if b.asset.id == asset.id and b.runs_at(moment.end_s)), None
            )
            if bed is None:
                kind = lasting if asset.loopable else strikes
                kind.append(_event(asset, moment, to_db(level), at))
                continue
        bed.swell(to_db(level), _swell(moment, at))
    lasting += [_bed_layer(bed, timeline.duration_s, at) for bed in beds]
    layers = [
        *_kept_below(lasting, timeline, CLEARANCE_DB, at),
        *_kept_below(strikes, timeline, STRIKE_CLEARANCE_DB, at),
    ]
    return Soundstage(tuple(layers), props.missing)


def _kept_below(
    layers: Sequence[Layer], timeline: Timeline, clearance_db: float, at: Floats
) -> list[Layer]:
    """Turn layers down together wherever they would get in the way of the words."""
    if not layers:
        return []
    ceiling = curves.speech_ceiling(at, timeline.placed, clearance_db)
    gain = 10 ** (curves.duck(_total_db(layers, at), ceiling) / 20)
    return [replace(layer, amplitude=layer.amplitude * gain) for layer in layers]


def _bed_of(
    chapter: Chapter, scenes: Sequence[Scene], beds: Sequence[Bed], moment: Moment
) -> Bed | None:
    """Return the bed that already plays what is mentioned."""
    paragraph = chapter.paragraph_at(moment.cue.at).index
    for scene in scenes:
        if scene.first_paragraph <= paragraph <= scene.last_paragraph:
            ambience = matching(scene.ambience, moment.cue.sound)
            if ambience is not None:
                return next((b for b in beds if (scene.id, ambience.sound) in b.serves), None)
    return None


def _swell(moment: Moment, at: Floats) -> Floats:
    """Rise while the words are said, bloom right after them, settle slowly."""
    begin = moment.peak_s - _attack(moment)
    hold = moment.end_s - moment.peak_s + _HOLD_S
    return curves.swell(at, begin, moment.peak_s, hold, _DECAY_S)


def _attack(moment: Moment) -> float:
    shortest, longest = _ATTACK_S
    return min(max(moment.peak_s - moment.begin_s, shortest), longest)


def _bed_layer(bed: Bed, duration_s: float, at: Floats) -> Layer:
    samples = _stereo(bed.asset)
    loudness = integrated_loudness(samples, WORKING_RATE)
    overlap = round(_LOOP_OVERLAP_S * WORKING_RATE)
    if not bed.asset.loopable and len(samples) > 3 * overlap:
        samples = crossfade_loop(samples, overlap)
    half = SCENE_FADE_S / 2
    start = 0.0 if bed.start_s <= half else bed.start_s - half
    end = duration_s if bed.end_s + half >= duration_s else bed.end_s + half
    envelope = curves.fade(at, start, end, in_s=SCENE_FADE_S, out_s=SCENE_FADE_S)
    return Layer(
        asset=bed.asset,
        samples=np.asarray(samples * from_db(-loudness), dtype=np.float32),
        start_s=start,
        end_s=end,
        loops=True,
        amplitude=envelope * bed.amplitude,
    )


def _event(asset: SoundAsset, moment: Moment, level_db: float, at: Floats) -> Layer:
    """Bring in a sound that is not already there, once."""
    samples = _stereo(asset)
    if asset.loopable:
        # Something that goes on, like rain, comes and goes the way a bed swells.
        start = max(0.0, moment.peak_s - _attack(moment))
        end = moment.end_s + _HOLD_S + _DECAY_S
        envelope = _swell(moment, at)
    else:
        onset = _onset(samples)
        # Recordings often wait for the thunder; listeners should not.
        skipped = 0.0 if asset.whole else max(0.0, onset - _LONGEST_LEAD_IN_S)
        samples = samples[round(skipped * WORKING_RATE) :]
        start = max(0.0, moment.peak_s - _EVENT_LEAD_S - (onset - skipped))
        end = start + len(samples) / WORKING_RATE
        if asset.whole:
            envelope = curves.fade(at, start, end, in_s=0.03, out_s=0.5) * _receding(at, moment)
        else:
            end = min(end, start + _LONGEST_EVENT_S, float(at[-1]))
            out_s = min(_DECAY_S, (end - start) / 2)
            envelope = curves.fade(at, start, end, in_s=0.03, out_s=out_s)
    loudness = loudest_moment(samples, WORKING_RATE)
    return Layer(
        asset=asset,
        samples=np.asarray(samples * from_db(-loudness), dtype=np.float32),
        start_s=start,
        end_s=end,
        loops=asset.loopable,
        amplitude=envelope * from_db(level_db),
    )


def _receding(at: Floats, moment: Moment) -> Floats:
    """Step back after the first strokes."""
    gone = np.clip((at - moment.peak_s - _FOREGROUND_S) / _DECAY_S, 0, 1)
    return np.asarray(10 ** (_RECEDED_DB * gone / 20))


def _onset(samples: Samples) -> float:
    """Return after how many seconds a recording really gets going."""
    level = level_track(samples.mean(axis=1), WORKING_RATE, window_s=0.05)
    return float(np.argmax(level > level.max() - _ONSET_BELOW_PEAK_DB)) * LEVEL_STEP_S


def _total_db(layers: Sequence[Layer], at: Floats) -> Floats:
    """Return how loud all layers are together at every moment, as they really sound."""
    power = np.full(len(at), 1e-12)
    for layer in layers:
        meter = LoudnessMeter(WORKING_RATE)
        meter.feed(np.concatenate([layer.samples, layer.samples[: WORKING_RATE // 2]]))
        moments = meter.momentary()
        inside = at - layer.start_s
        if layer.loops:
            inside = inside % (len(layer.samples) / WORKING_RATE)
        # Each window of the meter spans 0.4 s and is centred 0.2 s after its start.
        centres = 0.2 + 0.1 * np.arange(len(moments))
        power += (layer.amplitude * 10 ** (np.interp(inside, centres, moments) / 20)) ** 2
    return np.asarray(10 * np.log10(power))


def _stereo(asset: SoundAsset) -> Samples:
    samples = resample(asset.clip, WORKING_RATE).samples
    return samples if samples.ndim == 2 else np.stack([samples, samples], axis=1)
