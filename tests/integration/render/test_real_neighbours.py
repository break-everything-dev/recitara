"""A chapter through the real packages: casting, spoken text, checks, an engine and sounds.

eSpeak NG is not pretty, but it is quick, needs no model and really speaks.
"""

from pathlib import Path

import numpy as np
import pytest
import soundfile
from manuscripts import build

from recitara.audio.loudness import integrated_loudness
from recitara.casting import assign_voices, design_voice
from recitara.domain.cast import NARRATOR_ID, Cast, Character, CharacterRole
from recitara.domain.delivery import Delivery, Loudness
from recitara.domain.evidence import Attributed
from recitara.domain.report import Verdict
from recitara.domain.script import Ambience, Room, Scene
from recitara.domain.settings import ProductionSettings
from recitara.domain.voice import Gender, VoiceDesign
from recitara.render import render_chapter
from recitara.soundscape import SoundscapeConfig, create_library
from recitara.speechtext import Lexicon
from recitara.tts.registry import get_engine

SETTINGS = ProductionSettings()


@pytest.fixture
def cast() -> Cast:
    woman = VoiceDesign(gender=Attributed(value=Gender.FEMALE), age=Attributed(value=70))
    characters = (
        Character(id=NARRATOR_ID, name="Narrator", role=CharacterRole.NARRATOR),
        Character(id="umney", name="Mrs. Umney", design=woman),
    )
    return Cast(characters=tuple(design_voice(c) for c in characters))


def test_a_scene_is_performed_checked_and_mixed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cast: Cast
) -> None:
    engine = get_engine("espeak")
    if not engine.status().available:
        pytest.skip("eSpeak NG is not installed")
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path / "home"))
    chapter, script = build(
        "Mrs. Umney looked at the dull red stain by the fireplace, and she trembled.",
        ["umney:“Blood has been spilt on that spot in 1575,”", " she said in a low voice."],
        "A fearful peal of thunder shook the house. Mr. Otis lit a long cigar.",
        heading="I",
        scenes=(
            Scene(
                id="s",
                first_paragraph=1,
                last_paragraph=3,
                room=Room.LARGE_ROOM,
                ambience=(Ambience(sound="rain on the windows"),),
            ),
        ),
        cues={"peal of thunder": "thunder"},
        deliveries={"c0-p2-s0": Delivery(loudness=Loudness.WHISPER)},
    )

    result = render_chapter(
        chapter,
        script,
        assign_voices(cast, engine),
        SETTINGS,
        engine=engine,
        sounds=create_library(SoundscapeConfig(allow_download=False)),
        recogniser=None,
        target=tmp_path / "ch-001.flac",
        cache_dir=tmp_path / "cache",
        lexicon=Lexicon(entries={"Umney": "Umnee"}),
    )

    assert [e.segment_id for e in result.timeline] == [s.id for s in script.segments]
    assert {c.audibility.verdict for c in result.report.clips} <= {Verdict.PASS, Verdict.WARN}
    assert all(c.duration_s > 0.2 and c.take_id for c in result.report.clips)
    assert len(result.credits) == 2, "rain and thunder"
    samples, rate = soundfile.read(result.path, dtype="float32")
    assert samples.shape[1] == 2
    assert integrated_loudness(samples, rate) == pytest.approx(
        SETTINGS.output.loudness_lufs, abs=1.5
    )
    last = result.timeline[-1]
    quiet = samples[round((last.end_s + 0.3) * rate) : round((last.end_s + 0.8) * rate)]
    assert np.sqrt(np.mean(quiet**2)) > 1e-4, "the rain goes on after the last word"
