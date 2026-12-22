"""What the user decided stays, and small changes cause little work."""

from pathlib import Path

import pytest
from studio_fakes import ToneEngine

from recitara.domain.cast import VoicePhase
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.voice import EngineVoice
from recitara.project.errors import InvalidChangeError
from recitara.project.studio import Studio


@pytest.fixture
def studio(make_studio) -> Studio:
    return make_studio(ToneEngine("tones"), ToneEngine("beeps"))


@pytest.fixture
def analysed(studio: Studio, book_file: Path) -> str:
    project_id = studio.intake.from_paths([book_file]).id
    studio.reading.analyse(project_id, provider="home")
    return project_id


def alice(studio: Studio, project_id: str):
    found = studio.casts.get(project_id).get("alice")
    assert found is not None
    return found


# --- Stages of life --------------------------------------------------


def test_stages_of_life_are_the_users_and_get_voices(studio: Studio, analysed: str) -> None:
    before = alice(studio, analysed)
    older = before.design.model_copy(update={"age": Attributed(value=70)})
    later = VoicePhase(label="Later", chapter=1, paragraph=0, design=older, voices=before.voices)
    stored = studio.casts.replace_character(
        analysed, before.model_copy(update={"phases": (later,)})
    )
    assert stored.phases_edited
    assert not stored.voice_locked
    assert stored.voices == before.voices
    assert stored.phases[0].voices["tones"] != before.voices["tones"]
    studio.reading.analyse(analysed)
    assert alice(studio, analysed).phases == stored.phases
    # Taking them away is a decision, too.
    studio.casts.replace_character(analysed, stored.model_copy(update={"phases": ()}))
    assert alice(studio, analysed).phases_edited


def test_only_the_stage_that_was_described_anew_changes_its_voice(
    studio: Studio, analysed: str
) -> None:
    before = alice(studio, analysed)
    old = before.design.model_copy(update={"age": Attributed(value=70)})
    phases = tuple(VoicePhase(label=f"No. {n}", chapter=n, paragraph=0, design=old) for n in (1, 2))
    first = studio.casts.replace_character(analysed, before.model_copy(update={"phases": phases}))
    ancient = old.model_copy(update={"age": Attributed(value=95)})
    changed = first.phases[1].model_copy(update={"design": ancient})
    second = studio.casts.replace_character(
        analysed, first.model_copy(update={"phases": (first.phases[0], changed)})
    )
    assert second.voices == first.voices
    assert second.phases[0] == first.phases[0]
    assert second.phases[1].voices != first.phases[1].voices
    assert second.phases[1].design.age.basis is Basis.USER


def test_a_voice_picked_together_with_a_description_is_a_choice(
    studio: Studio, analysed: str
) -> None:
    before = alice(studio, analysed)
    picked = {"tones": EngineVoice(engine="tones", params={"hz": 999})}
    design = before.design.model_copy(update={"age": Attributed(value=9)})
    stored = studio.casts.replace_character(
        analysed, before.model_copy(update={"voices": picked, "design": design})
    )
    assert stored.voice_locked
    assert stored.voices == picked


# --- Scripts --------------------------------------------------


def test_what_was_changed_in_a_whole_script_survives(studio: Studio, analysed: str) -> None:
    script = studio.scripts.get(analysed, 0)
    line = script.segments[1]
    given = line.model_copy(update={"speaker": "tom"})  # The client forgets to say who decided.
    last = script.segments[-1]
    middle = (last.start + last.end) // 2
    halves = (
        last.model_copy(update={"end": middle}),
        last.model_copy(update={"id": "mine", "start": middle, "speaker": "alice"}),
    )
    edited = (script.segments[0], given, *script.segments[2:-1], *halves)
    stored = studio.scripts.replace(
        analysed, script.model_copy(update={"segments": edited, "scenes": ()})
    )
    assert stored.segments[1].speaker_basis is Basis.USER
    assert stored.segments[0] == script.segments[0]
    assert stored.sounds_edited
    studio.reading.analyse(analysed)
    after = studio.scripts.get(analysed, 0)
    assert [(s.speaker, s.start) for s in after.segments] == [
        (s.speaker, s.start) for s in stored.segments
    ]
    assert after.scenes == ()


def test_a_line_keeps_to_its_paragraph(studio: Studio, analysed: str) -> None:
    script = studio.scripts.get(analysed, 0)
    first, second, *others = script.segments
    joined = first.model_copy(update={"end": second.end})
    with pytest.raises(InvalidChangeError, match="does not keep to its paragraph"):
        studio.scripts.replace(analysed, script.model_copy(update={"segments": (joined, *others)}))


def test_lines_are_counted_over_the_whole_book(studio: Studio, analysed: str) -> None:
    whole = [(c.id, c.line_count) for c in studio.casts.get(analysed).characters]
    studio.reading.analyse(analysed, chapters=[0])
    assert [(c.id, c.line_count) for c in studio.casts.get(analysed).characters] == whole
    assert dict(whole)["alice"] == 2


# --- Settings --------------------------------------------------


def test_an_unknown_engine_is_not_saved(studio: Studio, analysed: str) -> None:
    with pytest.raises(InvalidChangeError, match=r"engine “foo”\. Choose from: auto, ton"):
        studio.details.update(analysed, settings={"engine": "foo"})
    assert studio.details.get(analysed).settings.engine == "auto"


@pytest.mark.parametrize(
    "settings",
    [
        {"output": {"sample_rate": 48000}},
        {"pauses": {"paragraph": 1.5}},
        {"soundscape": {"bed_level": 0.1}},
    ],
)
def test_what_is_around_the_voices_needs_no_new_recording(
    studio: Studio, analysed: str, settings: dict
) -> None:
    studio.production.render(analysed)
    studio.details.update(analysed, settings=settings)
    stage = studio.details.get(analysed).stages.rendered
    assert (stage.stale, stage.remix_only) == (True, (0, 1, 2))
    assert stage.message == "3 chapters will be put together again (seconds each)."
    assert all(c.remix_only for c in studio.details.chapters(analysed))
    studio.casts.recast(analysed, "tom")
    stage = studio.details.get(analysed).stages.rendered
    assert stage.remix_only == (1, 2)
    outcome = studio.production.render(analysed)
    assert (outcome.recorded, outcome.remixed) == ((0,), (1, 2))
    assert outcome.summary.startswith("Recorded 1 chapter and put 2 chapters together again;")


# --- Memory --------------------------------------------------


def test_models_leave_the_memory_when_they_have_not_been_used(make_studio, book_file) -> None:
    engine = ToneEngine()
    studio = make_studio(engine)
    project_id = studio.intake.from_paths([book_file]).id
    studio.reading.analyse(project_id)
    studio.release_unused()
    assert engine.closed == 0  # Used a moment ago: somebody may be trying voices.
    studio._workspace.engines.close(unused_for_s=0)
    assert engine.closed == 1
    assert studio.listening.audition(project_id, "tom").clip.duration_s > 0
