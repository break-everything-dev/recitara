"""What the user decided: recognising it when it is made, and keeping it afterwards.

A client may send back a whole script or character with one thing changed. Whatever
differs from what was stored is marked as the user's, whether the client did so or not,
and no later analysis overrules it.
"""

from collections.abc import Sequence
from itertools import groupby

from recitara.domain.cast import Character, VoicePhase
from recitara.domain.evidence import Basis
from recitara.domain.script import ChapterScript, Scene, Segment, SoundCue
from recitara.domain.voice import EngineVoice, VoiceDesign

_MINE: dict[str, object] = {"basis": Basis.USER, "reason": "", "evidence": ()}

# --- Characters ----------------------------------------------------------------------


def decided_character(before: Character | None, after: Character) -> Character:
    """Mark what the user changed about a character."""
    if before is None:
        return after
    return after.model_copy(
        update={
            "design": _decided_design(before.design, after.design),
            "phases": tuple(
                phase.model_copy(update={"design": _decided_design(twin.design, phase.design)})
                if (twin := twin_of(phase, before.phases))
                else phase
                for phase in after.phases
            ),
            "phases_edited": before.phases_edited
            or after.phases_edited
            or _stages(before) != _stages(after),
            "voice_locked": after.voice_locked or _picked(before, after),
        }
    )


def twin_of(phase: VoicePhase, phases: Sequence[VoicePhase]) -> VoicePhase | None:
    """Find the same stage of life in another version: same beginning, or same name."""
    start = (phase.chapter, phase.paragraph)
    same_start = (p for p in phases if (p.chapter, p.paragraph) == start)
    return next(same_start, None) or next((p for p in phases if p.label == phase.label), None)


def _picked(before: Character, after: Character) -> bool:
    """Tell whether a voice was chosen by hand."""
    pairs = [(before.voices, after.voices)]
    pairs += [
        (twin.voices, phase.voices)
        for phase in after.phases
        if (twin := twin_of(phase, before.phases))
    ]
    return any(voice != old.get(engine) for old, new in pairs for engine, voice in new.items())


def without_outdated_voices(before: Character, after: Character) -> Character:
    """Drop voices that were cast for a description the user has just changed.

    A voice that is locked, or was changed together with the description, is a choice.
    """
    if after.voice_locked:
        return after

    def fitting(old: Character | VoicePhase, new: Character | VoicePhase) -> dict[str, EngineVoice]:
        outdated = old.voices == new.voices and not _same_sound(old.design, new.design)
        return {} if outdated else new.voices

    return after.model_copy(
        update={
            "voices": fitting(before, after),
            "phases": tuple(
                # A new stage of life starts as a copy of the usual voice.
                p.model_copy(update={"voices": fitting(twin_of(p, before.phases) or before, p)})
                for p in after.phases
            ),
        }
    )


def _stages(character: Character) -> list[VoicePhase]:
    return [phase.model_copy(update={"voices": {}}) for phase in character.phases]


def _decided_design(before: VoiceDesign, after: VoiceDesign) -> VoiceDesign:
    changed = {}
    for name in VoiceDesign.model_fields:
        old, new = getattr(before, name), getattr(after, name)
        if name != "description" and new.value != old.value and new.basis is not Basis.USER:
            changed[name] = new.model_copy(update={**_MINE, "confidence": 1.0})
    return after.model_copy(update=changed)


def _same_sound(one: VoiceDesign, other: VoiceDesign) -> bool:
    """Tell whether two designs describe the same voice, however we know about it."""
    names = [name for name in VoiceDesign.model_fields if name != "description"]
    values = [[getattr(design, name).value for name in names] for design in (one, other)]
    return values[0] == values[1] and one.description == other.description


# --- Scripts -------------------------------------------------------------------------


def decided_script(before: ChapterScript, after: ChapterScript) -> ChapterScript:
    """Mark what the user changed about a script."""
    old = {(s.start, s.end): s for s in before.segments}
    segments = tuple(_decided_segment(old.get((s.start, s.end)), s) for s in after.segments)
    sounds_changed = before.scenes != after.scenes or before.cues != after.cues
    scenes = {scene.id: scene for scene in before.scenes}
    cues = {cue.id: cue for cue in before.cues}
    return after.model_copy(
        update={
            "segments": segments,
            "scenes": tuple(decided_scene(scenes.get(s.id), s) for s in after.scenes),
            "cues": tuple(_decided_cue(cues.get(c.id), c) for c in after.cues),
            "sounds_edited": before.sounds_edited or after.sounds_edited or sounds_changed,
        }
    )


def _decided_segment(before: Segment | None, after: Segment) -> Segment:
    changed: dict[str, object] = {}
    # A line with other limits than any before was cut by hand, and so was its speaker.
    if before is None or before.speaker != after.speaker:
        changed |= {"speaker_basis": Basis.USER, "speaker_confidence": 1.0}
    if before is not None and _bare(before) != _bare(after):
        directed = {"basis": Basis.USER, "evidence": ()}
        changed["delivery"] = after.delivery.model_copy(update=directed)
    return after.model_copy(update=changed)


def _bare(segment: Segment) -> dict[str, object]:
    return segment.delivery.model_dump(exclude={"basis", "evidence"})


def decided_scene(before: Scene | None, after: Scene) -> Scene:
    """Mark the backgrounds of a scene that were not there before."""
    known = {(a.sound, a.level): a for a in before.ambience} if before else {}
    ambience = tuple(
        known.get((a.sound, a.level), a.model_copy(update=_MINE)) for a in after.ambience
    )
    return after.model_copy(update={"ambience": ambience})


def _decided_cue(before: SoundCue | None, after: SoundCue) -> SoundCue:
    same = before is not None and _heard(before) == _heard(after)
    return after if same else after.model_copy(update=_MINE)


def _heard(cue: SoundCue) -> tuple[object, ...]:
    return cue.at, cue.until, cue.sound, cue.level


# --- A new analysis ------------------------------------------------------------------


def keep_decisions(old: ChapterScript, new: ChapterScript) -> ChapterScript:
    """Carry what the user decided over to a script from a new analysis.

    Lines are matched by the exact text they cover, not by id. A paragraph the user cut
    differently is kept as it was.
    """
    before = {(s.start, s.end): s for s in old.segments}
    fresh = {(s.start, s.end) for s in new.segments}
    recut = {
        s.paragraph
        for s in old.segments
        if s.speaker_basis is Basis.USER and (s.start, s.end) not in fresh
    }
    kept = {n: list(group) for n, group in groupby(old.segments, key=lambda s: s.paragraph)}
    segments: list[Segment] = []
    for paragraph, group in groupby(new.segments, key=lambda s: s.paragraph):
        if paragraph in recut:
            segments += kept[paragraph]
        else:
            segments += (_with_decisions(before.get((s.start, s.end)), s) for s in group)
    update: dict[str, object] = {"segments": tuple(segments)}
    if old.sounds_edited:
        update |= {"scenes": old.scenes, "cues": old.cues, "sounds_edited": True}
    return new.model_copy(update=update)


def _with_decisions(before: Segment | None, segment: Segment) -> Segment:
    if before is None:
        return segment
    kept: dict[str, object] = {"take": before.take}
    if before.speaker_basis is Basis.USER:
        kept |= before.model_dump(include={"speaker", "speaker_basis", "speaker_confidence"})
    if before.delivery.basis is Basis.USER:
        kept["delivery"] = before.delivery
    return segment.model_copy(update=kept)
