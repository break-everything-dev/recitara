"""Everything a user can change in a script, each as a small recipe.

A recipe says how the script looks until the service has answered, and what the answer means.
The bridge of the script page pairs it with the request.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

from recitara.contract.requests import BackgroundRequest, CuePatch, ScenePatch, SegmentPatch
from recitara.domain.cast import Character
from recitara.domain.evidence import Basis
from recitara.domain.script import Ambience, ChapterScript, Scene, Segment, SoundCue

A = TypeVar("A")
Item = TypeVar("Item", Segment, Scene, SoundCue)


@dataclass(frozen=True)
class ScriptChange(Generic[A]):
    """What a change does to a script, before and after the answer ``A``."""

    expect: Callable[[ChapterScript], ChapterScript]
    settle: Callable[[ChapterScript, A], ChapterScript]


def _swap(items: Sequence[Item], changed: Item) -> tuple[Item, ...]:
    return tuple(changed if item.id == changed.id else item for item in items)


def _put_line(script: ChapterScript, line: Segment) -> ChapterScript:
    return script.model_copy(update={"segments": _swap(script.segments, line)})


def _put_cue(script: ChapterScript, cue: SoundCue) -> ChapterScript:
    return script.model_copy(update={"cues": _swap(script.cues, cue), "sounds_edited": True})


def _put_scene(script: ChapterScript, scene: Scene) -> ChapterScript:
    return script.model_copy(update={"scenes": _swap(script.scenes, scene), "sounds_edited": True})


def give_to_newcomer(line: str) -> ScriptChange[Character]:
    """Give a line to somebody who joins the cast with it.

    Only the service can say what they are called there, so nothing shows before it has answered.
    """

    def put(script: ChapterScript, joined: Character) -> ChapterScript:
        said = {"speaker": joined.id, "speaker_basis": Basis.USER, "speaker_confidence": 1.0}
        segments = tuple(s.model_copy(update=said) if s.id == line else s for s in script.segments)
        return script.model_copy(update={"segments": segments})

    return ScriptChange(lambda script: script, put)


def change_line(segment: Segment, patch: SegmentPatch) -> ScriptChange[Segment]:
    """Change who says a line, or how."""
    changes: dict[str, object] = {}
    if patch.speaker:
        changes |= {
            "speaker": patch.speaker,
            "speaker_basis": Basis.USER,
            "speaker_confidence": 1.0,
        }
    if patch.delivery:
        decided = {"basis": Basis.USER, "evidence": ()}
        changes["delivery"] = patch.delivery.model_copy(update=decided)
    expected = segment.model_copy(update=changes)
    return ScriptChange(lambda script: _put_line(script, expected), _put_line)


_DECIDED = {"basis": Basis.USER, "reason": "", "evidence": ()}
"""What the user says about a sound needs no evidence, and gets none."""


def change_cue(cue: SoundCue, patch: CuePatch) -> ScriptChange[SoundCue]:
    """Change what is heard at some words, or how loud. An unset level is the usual one."""
    changes = patch.model_dump(exclude_unset=True)
    expected = cue.model_copy(update={**changes, **_DECIDED})
    return ScriptChange(lambda script: _put_cue(script, expected), _put_cue)


def remove_cue(cue: SoundCue) -> ScriptChange[None]:
    """Take a sound away."""

    def without(script: ChapterScript) -> ChapterScript:
        left = tuple(other for other in script.cues if other.id != cue.id)
        return script.model_copy(update={"cues": left, "sounds_edited": True})

    return ScriptChange(without, lambda script, _: without(script))


def add_cue() -> ScriptChange[SoundCue]:
    """Add a sound. The service names it, so nothing shows before it has answered."""

    def put(script: ChapterScript, cue: SoundCue) -> ChapterScript:
        cues = tuple(sorted([*script.cues, cue], key=lambda c: c.at))
        return script.model_copy(update={"cues": cues, "sounds_edited": True})

    return ScriptChange(lambda script: script, put)


def change_scene(scene: Scene, patch: ScenePatch) -> ScriptChange[Scene]:
    """Change where a scene takes place, its mood, or what is heard behind it."""
    place = patch.model_dump(exclude_unset=True, exclude={"ambience"})
    changes: dict[str, object] = dict(place)
    if patch.ambience is not None:
        known = {bed.sound: bed for bed in scene.ambience}
        changes["ambience"] = tuple(
            _bed(wanted, known.get(wanted.sound)) for wanted in patch.ambience
        )
    expected = scene.model_copy(update=changes)
    return ScriptChange(lambda script: _put_scene(script, expected), _put_scene)


def _bed(wanted: BackgroundRequest, known: Ambience | None) -> Ambience:
    """Keep a sound that stays as it is, together with its evidence."""
    if known is not None and known.level == wanted.level:
        return known
    return Ambience(sound=wanted.sound, level=wanted.level, basis=Basis.USER)
