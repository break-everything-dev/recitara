"""Chapters rendered to disk and then measured from the file, as a listener gets them."""

import os
import shutil
import time
from collections.abc import Callable
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import soundfile
from conftest import SlowStarter, ToneLibrary, VowelEngine
from manuscripts import build
from scipy.signal import butter, sosfiltfilt

from recitara import casting, validation
from recitara.audio.loudness import LoudnessMeter, integrated_loudness, true_peak_dbtp
from recitara.contract.errors import explain
from recitara.domain.cast import Cast
from recitara.domain.clip import AudioClip
from recitara.domain.delivery import Delivery, Loudness
from recitara.domain.report import Verdict
from recitara.domain.script import Ambience, CoverageError, Room, Scene
from recitara.domain.settings import (
    OutputSettings,
    PauseSettings,
    ProductionSettings,
    ReadingStyle,
    SoundscapeSettings,
)
from recitara.domain.voice import EngineVoice
from recitara.ports import CancelledByUserError, HeardWord, RecitaraError, SoundAsset, SpeechRequest
from recitara.render import RenderedChapter, RenderError, render_chapter, render_segment
from recitara.speechtext import Lexicon, PlacedSound

pytestmark = pytest.mark.usefixtures("neighbours")

EXACT = ProductionSettings(variation=0)
QUIET = EXACT.model_copy(update={"soundscape": SoundscapeSettings(enabled=False)})
DRY = EXACT.model_copy(update={"soundscape": SoundscapeSettings(room_acoustics=False)})
LINE = "the old clock on the stairs had stopped long before anybody came home"

REAL_CHECK = validation.check_clip

Render = Callable[..., RenderedChapter]


@pytest.fixture
def render(tmp_path: Path, engine: VowelEngine) -> Render:
    def run(manuscript: Any, settings: ProductionSettings = DRY, **extra: Any) -> RenderedChapter:
        options = {"engine": engine, "sounds": None, "recogniser": None, **extra}
        return render_chapter(
            *manuscript,
            Cast(),
            settings,
            target=tmp_path / "out" / "ch-001.flac",
            cache_dir=tmp_path / "cache",
            **options,
        )

    return run


def band(path: Path, low: float, high: float) -> tuple[np.ndarray, int]:
    samples, rate = soundfile.read(path, dtype="float64", always_2d=True)
    sos = butter(6, [low, high], "bandpass", fs=rate, output="sos")
    return sosfiltfilt(sos, samples, axis=0).astype(np.float32), rate


def background(path: Path) -> np.ndarray:
    """Loudness of what is behind the voice, one value per 100 ms."""
    samples, rate = band(path, 5000, 7000)
    meter = LoudnessMeter(rate)
    meter.feed(samples)
    return meter.momentary()


def at(curve: np.ndarray, seconds: float) -> float:
    return float(curve[round((seconds - 0.2) / 0.1)])


def scene(first: int, last: int, *sounds: str, room: Room = Room.NONE) -> Scene:
    ambience = tuple(Ambience(sound=s) for s in sounds)
    return Scene(
        id=f"s{first}", first_paragraph=first, last_paragraph=last, room=room, ambience=ambience
    )


# --- The file ------------------------------------------------------------------------


def test_the_master_has_the_loudness_the_peak_and_the_format_asked_for(render: Render) -> None:
    chapter = build(f"{LINE}. ", [f"ann:“{LINE}!”"], heading="One")
    result = render(chapter, QUIET)
    info = soundfile.info(result.path)
    assert (info.format, info.subtype, info.samplerate, info.channels) == (
        "FLAC",
        "PCM_24",
        48000,
        1,
    )
    samples, rate = soundfile.read(result.path, dtype="float32")
    assert integrated_loudness(samples, rate) == pytest.approx(-19.0, abs=0.5)
    assert true_peak_dbtp(samples) <= -3.0
    assert result.report.loudness_lufs == pytest.approx(-19.0, abs=0.5)
    assert result.duration_s == pytest.approx(info.duration, abs=0.001)


def test_a_full_disk_is_called_that(render: Render, tmp_path: Path, monkeypatch) -> None:
    write = soundfile.SoundFile.write

    def refuse(file: soundfile.SoundFile, data: np.ndarray) -> None:
        if isinstance(file.name, BytesIO):
            write(file, data)
        else:
            raise soundfile.LibsndfileError(2)  # All it says is "System error".

    monkeypatch.setattr(soundfile.SoundFile, "write", refuse)
    with pytest.raises(soundfile.LibsndfileError):
        render(build("The rain fell."))
    monkeypatch.setattr(shutil, "disk_usage", lambda _: shutil._ntuple_diskusage(9, 9, 0))
    with pytest.raises(OSError, match="No space left") as full:
        render(build("The rain fell."))
    assert "The disk is full" in (explain(full.value) or "")
    assert not list(tmp_path.rglob("*.part"))


def test_a_loud_target_is_reached_without_going_over_the_peak(render: Render) -> None:
    loud = OutputSettings(loudness_lufs=-14, peak_dbtp=-1.5)
    result = render(build(f"{LINE}. " * 3), QUIET.model_copy(update={"output": loud}))
    samples, rate = soundfile.read(result.path, dtype="float32")
    assert integrated_loudness(samples, rate) == pytest.approx(-14.0, abs=0.5)
    assert true_peak_dbtp(samples) <= -1.5


def test_a_higher_output_rate_is_honoured(render: Render) -> None:
    fine = QUIET.model_copy(update={"output": OutputSettings(sample_rate=96_000)})
    result = render(build(f"{LINE}."), fine)
    info = soundfile.info(result.path)
    assert info.samplerate == 96_000
    assert info.duration == pytest.approx(result.duration_s, abs=0.001)


def test_pauses_hold_a_breath_of_air_instead_of_digital_silence(render: Render) -> None:
    result = render(build(f"{LINE}.", "* * *", f"{LINE}."), QUIET)
    first, second = result.timeline
    samples, rate = soundfile.read(result.path)
    pause = samples[round((first.end_s + 0.3) * rate) : round((second.start_s - 0.3) * rate)]
    assert -75 < 20 * np.log10(np.sqrt(np.mean(pause**2))) < -55
    assert second.start_s - first.end_s == pytest.approx(2.4, abs=0.02)


def test_everyone_is_equally_loud_except_who_whispers_or_shouts(render: Render) -> None:
    manner = {
        "c0-p2-s0": Delivery(loudness=Loudness.WHISPER),
        "c0-p3-s0": Delivery(loudness=Loudness.SHOUT),
    }
    lines = [f"{LINE}.", [f"ann:“{LINE}.”"], [f"bob:“{LINE}.”"], [f"ann:“{LINE}!”"]]
    result = render(build(*lines, deliveries=manner), QUIET)
    samples, rate = soundfile.read(result.path, dtype="float32")
    narrator, ann, whisper, shout = (
        integrated_loudness(samples[round(e.start_s * rate) : round(e.end_s * rate)], rate)
        for e in result.timeline
    )
    assert ann == pytest.approx(narrator, abs=0.5)
    assert -8.5 < whisper - narrator < -5.5
    assert 1.5 < shout - narrator < 3.5


def test_the_timeline_follows_the_text(render: Render, recogniser: SlowStarter) -> None:
    chapter, script = build(["ann:“Yes,”", " said Ann. ", "ann:“Now go.”"], f"{LINE}.")
    result = render((chapter, script), recogniser=recogniser)
    assert [e.segment_id for e in result.timeline] == [s.id for s in script.segments]
    edges = [t for e in result.timeline for t in (e.start_s, e.end_s)]
    assert edges == sorted(edges)
    assert edges[-1] < result.duration_s
    assert [c.start_s for c in result.report.clips] == [e.start_s for e in result.timeline]


def test_a_script_that_drops_a_word_is_never_rendered(render: Render, engine: VowelEngine) -> None:
    chapter, script = build(f"{LINE}.", "Lost.")
    with pytest.raises(CoverageError):
        render((chapter, script.model_copy(update={"segments": script.segments[:1]})))
    assert engine.requests == []


# --- Background ----------------------------------------------------------------------


def test_leaves_rest_at_five_percent_swell_to_fifty_and_settle_again(
    render: Render, library: ToneLibrary
) -> None:
    chapter = build(
        f"{LINE}. {LINE}.",
        "Then the wind rose.",
        f"{LINE}. {LINE}.",
        f"{LINE}.",
        scenes=(scene(0, 3, "wind in the trees"),),
        cues={"wind rose": "wind"},
    )
    result = render(chapter, sounds=library)
    sound = background(result.path)
    mention = result.timeline[1]
    rest = at(sound, mention.start_s - 2)
    assert rest == pytest.approx(-19 - 26, abs=1.0)
    bloom = result.timeline[2].start_s - mention.end_s
    assert 0.7 < bloom <= 1.25, "the pause makes room for the sound"
    peak = sound[round(mention.end_s / 0.1) - 2 : round(mention.end_s / 0.1) + 12].max()
    assert peak == pytest.approx(-19 - 6, abs=1.5)
    assert at(sound, mention.end_s + 6.5) == pytest.approx(rest, abs=1.0)


@pytest.mark.parametrize(("sound", "clearance"), [("thunder", 5.5), ("rain", 9.0)])
def test_words_stay_well_above_the_background(
    render: Render, library: ToneLibrary, sound: str, clearance: float
) -> None:
    """Even a whisper right after a clap of thunder, which may come closer than the rain."""
    engine = VowelEngine(loudness=True)  # so that no breath is added in the band we measure
    chapter = build(
        f"{LINE}.",
        [f"bob:“the {sound} {LINE} and {LINE} again.”"],
        cues={f"the {sound}": sound},
        deliveries={"c0-p1-s0": Delivery(loudness=Loudness.WHISPER)},
    )
    result = render(chapter, sounds=library, engine=engine)
    behind = background(result.path)
    voice, rate = band(result.path, 60, 4000)
    for entry in result.timeline:
        words = voice[round(entry.start_s * rate) : round(entry.end_s * rate)]
        during = behind[round(entry.start_s / 0.1) : round(entry.end_s / 0.1) - 4]
        assert integrated_loudness(words, rate) - during.max() >= clearance


def test_sounds_that_do_not_exist_are_mentioned(render: Render, library: ToneLibrary) -> None:
    chapter = build(
        f"{LINE}. {LINE}.",
        "A panel slid open. The thunder rolled.",
        scenes=(scene(0, 1, "a feeling of doom", "rain"),),
        cues={"panel slid": "sliding panel", "thunder": "thunder"},
    )
    (remark,) = render(chapter, sounds=library).report.remarks
    assert "a feeling of doom, sliding panel" in remark
    assert "thunder" not in remark
    assert render(build(f"{LINE}."), sounds=library).report.remarks == ()


def test_an_event_is_heard_once_where_it_is_mentioned(render: Render, library: ToneLibrary) -> None:
    words = f"{LINE}. {LINE}."
    chapter = build(words, "There was thunder.", words, words, cues={"thunder": "thunder"})
    result = render(chapter, sounds=library)
    sound = background(result.path)
    mention = result.timeline[1].end_s
    assert abs(float(np.argmax(sound)) * 0.1 + 0.2 - mention) < 0.6
    assert at(sound, result.timeline[1].start_s - 1) < -60
    assert at(sound, mention + 5) < -60
    assert [c.title for c in result.credits] == ["Thunder"]


def test_a_recording_that_waits_for_its_thunder_is_started_later(render: Render) -> None:
    class Patient(ToneLibrary):
        def find(self, description: str, *, loop: bool, seed: int = 0) -> SoundAsset | None:
            asset = super().find(description, loop=loop, seed=seed)
            assert asset is not None
            calm = 0.02 * asset.clip.samples[: 48_000 // 2]
            waiting = np.concatenate([calm] * 30 + [asset.clip.samples])
            return replace(asset, clip=AudioClip(waiting, 48_000))

    chapter = build(f"{LINE}. {LINE}.", "There was thunder.", LINE, cues={"thunder": "thunder"})
    result = render(chapter, sounds=Patient())
    sound = background(result.path)
    mention = result.timeline[1].end_s
    assert abs(float(np.argmax(sound)) * 0.1 + 0.2 - mention) < 0.6
    assert at(sound, mention - 3) < -65


class Belfry(ToneLibrary):
    """Twelve strokes, two and a half seconds apart."""

    def find(self, description: str, *, loop: bool, seed: int = 0) -> SoundAsset | None:
        t = np.arange(round(2.5 * 48_000)) / 48_000
        stroke = 0.2 * np.sin(2 * np.pi * 6000 * t) * np.exp(-3 * t)
        strokes = np.tile(np.stack([stroke, stroke], axis=1), (12, 1)).astype(np.float32)
        clip = AudioClip(strokes, 48_000)
        return SoundAsset("bell", "Bell", clip, loopable=False, licence="CC0", whole=True)


def strokes_in(path: Path) -> np.ndarray:
    """Loudness of each stroke of the bell."""
    sound = background(path)
    peaks = (sound[1:-1] >= sound[:-2]) & (sound[1:-1] > sound[2:]) & (sound[1:-1] > -50)
    return sound[1:-1][peaks]


def test_midnight_has_twelve_strokes_and_the_story_goes_on_in_front(render: Render) -> None:
    after = [f"{LINE}, {LINE}, {LINE}."] * 6
    chapter = build(f"{LINE}.", "The bell struck midnight.", *after, cues={"midnight": "bell"})
    result = render(chapter, sounds=Belfry())
    strokes = strokes_in(result.path)
    assert len(strokes) == 12
    assert strokes[0] > -19 - 9
    assert strokes[4:].max() < -19 - 14


def test_a_chapter_does_not_end_in_the_middle_of_a_stroke(render: Render) -> None:
    """Not at the seventh stroke of twelve, and not with thunder cut off."""
    result = render(build("The bell struck midnight.", cues={"midnight": "bell"}), sounds=Belfry())
    assert len(strokes_in(result.path)) == 12
    assert result.duration_s > result.timeline[-1].end_s + 28

    hasty = DRY.model_copy(update={"pauses": PauseSettings(chapter_end=0.5)})
    chapter = build(f"{LINE}, and then came the thunder.", cues={"the thunder": "thunder"})
    result = render(chapter, hasty, sounds=ToneLibrary())
    samples, _ = soundfile.read(result.path)
    assert np.abs(samples[-240:]).max() < 0.02 * np.abs(samples).max()


def test_the_sound_comes_when_the_recogniser_heard_the_word(
    render: Render, library: ToneLibrary, recogniser: SlowStarter
) -> None:
    text = f"Thunder, {LINE}, {LINE}."
    recogniser.words = text.lower().replace(",", "").replace(".", "").split()
    chapter = build(text, f"{LINE}.", cues={"Thunder": "thunder"})
    result = render(chapter, sounds=library, recogniser=recogniser)
    first = result.timeline[0]
    loudest = float(np.argmax(background(result.path))) * 0.1 + 0.2
    assert loudest > first.start_s + 0.85 * (first.end_s - first.start_s)


def test_a_sound_mentioned_twice_in_a_row_swells_once_and_stays(
    render: Render, library: ToneLibrary
) -> None:
    chapter = build(
        f"{LINE}.", "Rain! Always rain!", f"{LINE}. {LINE}.", scenes=(scene(0, 2, "rain"),),
        cues={"Rain": "rain", "rain": "rain"},
    )  # fmt: skip
    result = render(chapter, sounds=library)
    sound = background(result.path)
    line = result.timeline[1]
    during = sound[round(line.start_s / 0.1) + 6 : round(line.end_s / 0.1)]
    assert during.min() > -19 - 13, "up from the first mention to the last"


def test_many_mentions_do_not_become_a_wall_of_sound(render: Render, library: ToneLibrary) -> None:
    chapter = build(
        *(f"There was thunder{'!' * n} Again." for n in range(1, 13)),
        cues={f"thunder{'!' * n} Again": "rain" if n % 2 else "thunder" for n in range(1, 13)},
    )
    render(chapter, sounds=library)
    assert 1 <= len(library.asked) <= 6


def test_the_same_rain_goes_on_when_the_scene_changes(render: Render, library: ToneLibrary) -> None:
    text = f"{LINE}. {LINE}."
    chapter = build(text, "* * *", text, scenes=(scene(0, 0, "rain"), scene(2, 2, "rain outside")))
    result = render(chapter, sounds=library)
    sound = background(result.path)
    middle = sound[40:-50]
    assert middle.max() - middle.min() < 1.0
    assert len(result.credits) == 1


def test_different_scenes_crossfade_without_a_hole_and_the_ends_fade(
    render: Render, library: ToneLibrary
) -> None:
    text = f"{LINE}. {LINE}."
    chapter = build(text, text, scenes=(scene(0, 0, "rain"), scene(1, 1, "wind")))
    result = render(chapter, sounds=library)
    sound = background(result.path)
    change = round(result.timeline[1].start_s / 0.1)
    assert sound[change - 25 : change + 25].min() > -19 - 26 - 4
    assert sound[0] < -55
    assert sound[-1] < -52


def test_plain_reading_keeps_the_place_but_not_the_drama(
    render: Render, library: ToneLibrary
) -> None:
    text = f"{LINE}. {LINE}."
    chapter = build(
        text, "The wind rose. Thunder!", text,
        scenes=(scene(0, 2, "wind"),), cues={"wind rose": "wind", "Thunder": "thunder"},
    )  # fmt: skip
    plain = DRY.model_copy(update={"reading_style": ReadingStyle.PLAIN})
    sound = background(render(chapter, plain, sounds=library).path)
    assert sound[40:-50].max() < -19 - 24


def test_characters_stand_in_the_room_and_the_narrator_does_not(render: Render) -> None:
    in_church = (scene(0, 1, room=Room.CHURCH),)
    chapter = build(f"{LINE}.", [f"ann:“{LINE}.”"], scenes=in_church)
    result = render(chapter, EXACT, sounds=ToneLibrary())
    samples, rate = soundfile.read(result.path)
    side = samples[:, 0] - samples[:, 1]

    def width(start: float, end: float) -> float:
        return float(np.sqrt(np.mean(side[round(start * rate) : round(end * rate)] ** 2)))

    narrator, ann = result.timeline
    assert width(narrator.start_s, narrator.end_s) < 1e-5
    assert width(ann.start_s, ann.end_s) > 1e-3
    assert width(ann.end_s + 0.2, ann.end_s + 0.8) > 1e-4, "the church rings on"


@pytest.mark.parametrize(("settings", "channels"), [(EXACT, 2), (QUIET, 1)])
def test_all_chapters_of_a_production_have_the_same_channels(
    render: Render, library: ToneLibrary, settings: ProductionSettings, channels: int
) -> None:
    """Otherwise players make every chapter without a sound 3 dB louder than the others."""
    with_sound = build(f"{LINE}.", scenes=(scene(0, 0, "rain", room=Room.HALL),))
    without = build(f"{LINE}.", scenes=(scene(0, 0, "a feeling"),))
    for chapter in (with_sound, without, build("* * *")):
        result = render(chapter, settings, sounds=library)
        assert soundfile.info(result.path).channels == channels


def test_the_narrator_is_equally_loud_in_every_chapter(
    render: Render, library: ToneLibrary
) -> None:
    """Whatever else is in it: nothing, rain and thunder, or a long whispered scene."""
    whisper = Delivery(loudness=Loudness.WHISPER)
    chapters = [
        build(f"{LINE}. {LINE}."),
        build(
            f"{LINE}. {LINE}.",
            "Thunder!",
            scenes=(scene(0, 1, "rain"),),
            cues={"Thunder": "thunder"},
        ),
        build(
            f"{LINE}. {LINE}.",
            *([f"ann:“{LINE}, {LINE}.”"] for _ in range(4)),
            deliveries={f"c0-p{n}-s0": whisper for n in range(1, 5)},
        ),
    ]
    levels = []
    for chapter in chapters:
        result = render(chapter, sounds=library)
        voice, rate = band(result.path, 60, 4000)
        line = result.timeline[0]
        left = voice[round(line.start_s * rate) : round(line.end_s * rate), 0]
        levels.append(integrated_loudness(left, rate))
    assert max(levels) - min(levels) < 0.3


# --- Takes ---------------------------------------------------------------------------


def test_a_chapter_called_i_is_announced_as_one(render: Render, engine: VowelEngine) -> None:
    render(build(f"I {LINE}.", heading="I"))
    heading, body = (request.text for request in engine.requests)
    assert heading == "One"
    assert body.startswith("I ")


def test_a_second_run_speaks_only_what_changed(render: Render, engine: VowelEngine) -> None:
    paragraphs = [f"{LINE}.", [f"ann:“{LINE}.”"], f"{LINE}!"]
    first = render(build(*paragraphs))
    assert len(engine.requests) == 3
    before = first.path.read_bytes()
    render(build(*paragraphs))
    assert len(engine.requests) == 3
    assert first.path.read_bytes() == before, "the same input gives the same file"
    render(build(*paragraphs, deliveries={"c0-p1-s0": Delivery(pace=1.2)}))
    assert len(engine.requests) == 4


@pytest.mark.parametrize("deterministic", [False, True])
def test_a_retake_speaks_one_line_again_and_differently(
    render: Render, engine: VowelEngine, deterministic: bool
) -> None:
    engine.capabilities = engine.capabilities.model_copy(update={"deterministic": deterministic})
    chapter, script = build(f"{LINE}.", [f"ann:“{LINE}.”"], f"{LINE}!")
    render((chapter, script))
    before = engine.requests[1]
    engine.requests.clear()
    segments = [
        s.model_copy(update={"take": 1}) if s.id == "c0-p1-s0" else s for s in script.segments
    ]

    render((chapter, script.model_copy(update={"segments": tuple(segments)})))

    (again,) = engine.requests
    assert again.text == before.text
    assert again.seed != before.seed
    assert (again.delivery.pace != before.delivery.pace) is deterministic


def test_twenty_retakes_are_twenty_different_requests(render: Render) -> None:
    engine = VowelEngine(deterministic=True)
    chapter, script = build(f"{LINE}.")
    for take in range(20):
        line = script.segments[0].model_copy(update={"take": take})
        render((chapter, script.model_copy(update={"segments": (line,)})), engine=engine)
    assert len({request.delivery.pace for request in engine.requests}) == 20


def test_a_take_keeps_its_name_until_it_is_recorded_again(render: Render, tmp_path: Path) -> None:
    class Moody(VowelEngine):
        """Never says anything twice in the same way, like most neural engines."""

        def synthesise(self, request: SpeechRequest) -> AudioClip:
            clip = super().synthesise(request)
            fade = np.linspace(1, 1 - 0.02 * len(self.requests), len(clip.samples))
            return AudioClip((clip.samples * fade).astype(np.float32), clip.sample_rate)

    engine = Moody()
    chapter = build(f"{LINE}.", f"{LINE}!")

    def names() -> list[str]:
        return [clip.take_id for clip in render(chapter, engine=engine).report.clips]

    first = names()
    assert len(set(first)) == 2
    assert names() == first
    louder = QUIET.model_copy(update={"output": OutputSettings(loudness_lufs=-16)})
    remixed = render(chapter, louder, engine=engine).report.clips
    assert [clip.take_id for clip in remixed] == first, "only the mix changed"
    shutil.rmtree(tmp_path / "cache")
    assert not set(names()) & set(first)


def test_two_people_with_one_voice_keep_their_names(
    render: Render, monkeypatch: pytest.MonkeyPatch
) -> None:
    same = EngineVoice(engine="vowels", params={"who": "bob"})
    monkeypatch.setattr(casting, "voice_for", lambda *args, **kwargs: same)
    one = build(["ann:“Yes, yes, yes.”"])
    other = build(["bob:“Yes, yes, yes.”"])
    assert [render(c).report.clips[0].speaker for c in (one, other)] == ["ann", "bob"]


def test_a_bad_take_is_repeated_and_a_hopeless_one_is_reported(
    render: Render, engine: VowelEngine
) -> None:
    engine.mumbles = {"Bad luck once.": 1, "Hopeless": 99}
    result = render(build("Bad luck once.", "Hopeless", f"{LINE}."))
    lucky, hopeless, fine = result.report.clips
    assert (lucky.verdict, lucky.attempts) == (Verdict.PASS, 2)
    assert (hopeless.verdict, hopeless.attempts) == (Verdict.FAIL, 3)
    assert (fine.verdict, fine.attempts) == (Verdict.PASS, 1)
    assert result.report.failed == (hopeless,)
    assert engine.requests[0].seed != engine.requests[1].seed


def test_an_engine_that_repeats_itself_gets_shorter_pieces_instead(
    tmp_path: Path, render: Render
) -> None:
    engine = VowelEngine(deterministic=True)
    text = "The rain fell on the roof, and the wind blew in the trees."
    engine.mumbles = {text: 99}
    result = render(build(text), engine=engine)
    assert [r.text for r in engine.requests] == [
        text,
        "The rain fell on the roof,",
        "and the wind blew in the trees.",
    ]
    assert result.report.clips[0].verdict is Verdict.PASS


def test_lines_are_said_in_their_context(render: Render, engine: VowelEngine) -> None:
    chapter = build(
        ["ann:“Go away,”", " said Ann, ", "ann:“or I shall call Mr. Otis.”"],
        ["bob:“Do. He is deaf and lives a long way off, as you know, and he is old.”"],
        "He sat down.",
        heading="I",
    )
    render(chapter)
    told = {r.text: (r.previous_text, r.next_text) for r in engine.requests}
    assert told["One"] == ("", "")
    before, after = told["said Ann,"]
    assert before == "“Go away,”"
    assert after.startswith("“or I shall call Mister Otis.”")
    assert told["“Go away,”"] == ("", ""), "Ann does not say 'said Ann'"
    assert told["He sat down."][0].endswith("he is old.”")


def test_a_refused_line_fails_the_chapter_but_keeps_everything_else(
    render: Render, engine: VowelEngine, tmp_path: Path
) -> None:
    chapter = build(f"{LINE}.", "Forbidden words.", f"{LINE}!")
    engine.refuses = {"Forbidden"}
    with pytest.raises(RenderError, match=r"Forbidden words.*declined"):
        render(chapter)
    assert not (tmp_path / "out" / "ch-001.flac").exists()
    engine.refuses, engine.requests = set(), []
    render(chapter)
    assert [r.text for r in engine.requests] == ["Forbidden words."]


def test_a_broken_recogniser_stops_the_work_at_once(render: Render, engine: VowelEngine) -> None:
    class Broken(SlowStarter):
        def transcribe(self, clip: AudioClip, *, language: str = "en") -> list[HeardWord]:
            raise RecitaraError("The recognition model is damaged.")

    with pytest.raises(RecitaraError, match="model is damaged"):
        render(build(f"{LINE}.", f"{LINE}!", f"{LINE}?"), recogniser=Broken())
    assert len(engine.requests) == 1


def test_a_silent_take_is_reported_and_its_hiss_is_not_turned_up(render: Render) -> None:
    class Faint(VowelEngine):
        def synthesise(self, request: SpeechRequest) -> AudioClip:
            clip = super().synthesise(request)
            level = 1e-6 if "Nothing" in request.text else 1.0
            return AudioClip(clip.samples * np.float32(level), clip.sample_rate)

    result = render(build(f"{LINE}. {LINE}.", "Nothing."), engine=Faint())
    assert [c.verdict for c in result.report.clips] == [Verdict.PASS, Verdict.FAIL]
    samples, rate = soundfile.read(result.path)
    entry = result.timeline[1]
    assert np.abs(samples[round(entry.start_s * rate) : round(entry.end_s * rate)]).max() < 0.02


def test_no_sound_at_all_counts_as_a_refusal(render: Render) -> None:
    class Mute(VowelEngine):
        def synthesise(self, request: SpeechRequest) -> AudioClip:
            return AudioClip(np.zeros(0, dtype=np.float32), 24_000)

    with pytest.raises(RenderError, match="returned no sound"):
        render(build(f"{LINE}."), engine=Mute())


def test_parallel_engines_keep_the_order(render: Render) -> None:
    engine = VowelEngine(parallel_requests=4)
    chapter, script = build(*(f"Line {'x' * i} of many." for i in range(9)))
    result = render((chapter, script), engine=engine)
    assert [c.segment_ids[0] for c in result.report.clips] == [s.id for s in script.segments]


def test_a_new_recogniser_listens_again_without_speaking_again(
    render: Render, engine: VowelEngine, recogniser: SlowStarter
) -> None:
    chapter = build(f"{LINE}.", f"{LINE}!")
    render(chapter)
    spoken = len(engine.requests)
    render(chapter, recogniser=recogniser)
    assert (len(engine.requests), recogniser.calls) == (spoken, 2)
    render(chapter, recogniser=recogniser)
    assert recogniser.calls == 2


@pytest.mark.parametrize("stop_at", ["Second", "Mixing"])
def test_cancelling_leaves_no_half_finished_file(
    render: Render, tmp_path: Path, stop_at: str
) -> None:
    class Impatient:
        def update(self, stage: str, done: int, total: int, message: str = "") -> None:
            assert stage == "render"
            if message.startswith(stop_at):
                raise CancelledByUserError("Stopped.")

    with pytest.raises(CancelledByUserError):
        render(build("First line.", "Second line.", "Third line."), progress=Impatient())
    folder = tmp_path / "out"
    assert not folder.exists() or list(folder.iterdir()) == []


@pytest.mark.parametrize("variation", [0, 1])
def test_a_preview_is_the_same_take_as_in_the_chapter(
    render: Render, engine: VowelEngine, tmp_path: Path, variation: float
) -> None:
    settings = QUIET.model_copy(update={"variation": variation})
    chapter, script = build(f"{LINE}.", [f"ann:“{LINE}, {LINE}.”", " said Ann."])
    result = render((chapter, script), settings)
    spoken = len(engine.requests)
    clip = render_segment(
        chapter, script, "c0-p1-s0", Cast(), settings, engine=engine, cache_dir=tmp_path / "cache"
    )
    assert len(engine.requests) == spoken
    entry = result.timeline[1]
    assert clip.duration_s == pytest.approx(entry.end_s - entry.start_s, abs=0.01)
    samples, rate = soundfile.read(result.path, dtype="float32")
    around = samples[round(entry.start_s * rate) - 100 :]
    middle = clip.samples[rate // 2 : rate]
    window = around[rate // 2 : rate + 200]
    match = np.correlate(window, middle, "valid").max()
    likeness = match / np.sqrt(np.sum(middle**2) * np.sum(window[: len(middle)] ** 2))
    assert likeness > 0.95
    assert match / np.sum(middle**2) == pytest.approx(1.0, abs=0.06), "level within half a dB"


@pytest.mark.parametrize("ornament", ["* * *", "— — —"])
def test_a_chapter_without_words_is_a_short_silence_and_says_so(
    render: Render, engine: VowelEngine, ornament: str
) -> None:
    result = render(build(ornament, scenes=(scene(0, 0, "rain"),)), sounds=ToneLibrary())
    samples, _ = soundfile.read(result.path)
    assert 1 < result.duration_s < 5
    assert np.abs(samples).max() < 0.01
    assert engine.requests == []
    assert result.report.clips == ()
    assert result.report.loudness_lufs is None
    (remark,) = result.report.remarks
    assert "nothing to read" in remark


# --- Accidents -----------------------------------------------------------------------


def half(data: bytes) -> bytes:
    return data[: len(data) // 2]


@pytest.mark.parametrize(
    ("file", "damage"),
    [
        ("*.flac", lambda data: b""),
        ("*.flac", half),
        ("*.flac", lambda data: half(data) + bytes(len(data) - len(data) // 2)),
        ("*.json", lambda data: b""),
        ("*.json", half),
        ("*.json", lambda data: b'{"from": "another version"}'),
    ],
    ids=["no sound", "half the sound", "zeros", "no record", "half a record", "other record"],
)
def test_a_damaged_take_is_recorded_again(
    render: Render,
    engine: VowelEngine,
    tmp_path: Path,
    file: str,
    damage: Callable[[bytes], bytes],
) -> None:
    chapter = build(f"{LINE}.", f"{LINE}!")
    render(chapter)
    path = sorted((tmp_path / "cache").rglob(file))[0]
    path.write_bytes(damage(path.read_bytes()))
    engine.requests.clear()
    render(chapter)
    assert len(engine.requests) == 1
    render(chapter)
    assert len(engine.requests) == 1, "the damage is repaired"


def test_leftovers_of_a_killed_render_are_removed_but_not_those_of_a_running_one(
    render: Render, tmp_path: Path
) -> None:
    folder, cache = tmp_path / "out", tmp_path / "cache" / "ab"
    abandoned = [folder / ".mix-old" / "mix.w64", folder / ".ch-002.flac.part", cache / "x.tmp"]
    running = [folder / ".mix-new" / "mix.w64", folder / ".ch-003.flac.part"]
    long_ago = time.time() - 7200
    for path in (*abandoned, *running):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"sound")
    for path in (*abandoned, abandoned[0].parent):
        os.utime(path, (long_ago, long_ago))
    render(build(f"{LINE}."))
    assert not any(path.exists() for path in (*abandoned, abandoned[0].parent))
    assert all(path.exists() for path in running)


# --- Sounds of words --------------------------------------------------------------------


def told(**sounds: str) -> Lexicon:
    return Lexicon(
        sounds=sounds, places=(PlacedSound(chapter=0, start=6, written="read", ipa="rɛd"),)
    )


def test_the_voice_is_told_the_sounds_and_the_text_stays_as_it_is(
    render: Render, engine: VowelEngine
) -> None:
    render(
        build("Ann’s read what Siobhán’s cook wrote, every word of it."),
        lexicon=told(Siobhán="ʃɪˈvɔːn"),
    )
    (request,) = engine.requests
    marked = [(request.text[s.start : s.end], s.ipa) for s in request.sounds]
    assert marked == [("read", "rɛd"), ("Siobhán's", "ʃɪˈvɔːnz")]


def test_another_sound_for_a_word_records_only_the_lines_that_have_it(
    render: Render, engine: VowelEngine
) -> None:
    pages = build(f"{LINE}.", f"Siobhán said {LINE}.", f"{LINE} again.")
    render(pages, lexicon=Lexicon(sounds={"Siobhán": "ˈʃaʊbɑːn"}))
    assert len(engine.requests) == 3
    render(pages, lexicon=Lexicon(sounds={"Siobhán": "ʃɪˈvɔːn"}))
    assert ["Siobhán" in request.text for request in engine.requests[3:]] == [True]
    render(pages, lexicon=Lexicon(sounds={"Siobhán": "ʃɪˈvɔːn", "Nobody": "x"}))
    assert len(engine.requests) == 4


def test_a_line_tried_again_in_pieces_keeps_its_sounds(render: Render) -> None:
    engine = VowelEngine(deterministic=True)
    line = f"Then Siobhán came, {LINE}, and Siobhán left."
    engine.mumbles[line] = 1
    render(build(line), engine=engine, lexicon=Lexicon(sounds={"Siobhán": "ʃɪˈvɔːn"}))
    assert len(engine.requests) > 2
    for request in engine.requests:
        words = [request.text[s.start : s.end] for s in request.sounds]
        assert words == ["Siobhán"] * request.text.count("Siobhán")


class Ears:
    """Hears the last thing the engine said; a word it was given phonemes for as letters."""

    name = "test:ears"

    def __init__(self, engine: VowelEngine) -> None:
        self.engine = engine

    def transcribe(self, clip: AudioClip, *, language: str = "en") -> list[HeardWord]:
        request = self.engine.requests[-1]
        text = request.text
        for said in reversed(request.sounds):
            text = f"{text[: said.start]}{'K. V. S.' if said.ipa else 'Kvaseer'}{text[said.end :]}"
        words = text.split()
        step = clip.duration_s / len(words)
        return [HeardWord(w, i * step, (i + 1) * step) for i, w in enumerate(words)]


@pytest.mark.parametrize("deterministic", [False, True])
@pytest.mark.parametrize(("phonemes", "second"), [(True, [""]), (False, [])])
def test_a_name_that_is_spelt_out_is_said_again_in_the_other_way(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    deterministic: bool,
    phonemes: bool,
    second: list[str],
) -> None:
    """From its respelling after phonemes, and as it is written after a respelling."""
    monkeypatch.setattr(validation, "check_clip", REAL_CHECK)
    engine = VowelEngine(phonemes=phonemes, deterministic=deterministic)
    done = render_chapter(
        *build(f"Then Kvasir said {LINE}."),
        Cast(),
        QUIET,
        engine=engine,
        sounds=None,
        recogniser=Ears(engine),
        target=tmp_path / "one.flac",
        cache_dir=tmp_path / "cache",
        lexicon=Lexicon(sounds={"Kvasir": "ˈkvɑːsɪər"}),
    )
    assert [[s.ipa for s in r.sounds] for r in engine.requests] == [["ˈkvɑːsɪər"], second]
    (clip,) = done.report.clips
    assert (clip.verdict, clip.attempts) == (Verdict.PASS, 2)
    assert clip.words[0].heard in {"Kvaseer", "Kvasir"}


@pytest.mark.parametrize("phonemes", [True, False])
def test_a_stammer_that_went_wrong_is_left_out_the_second_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, phonemes: bool
) -> None:
    monkeypatch.setattr(validation, "check_clip", REAL_CHECK)

    class MumblesAttempts(Ears):
        def transcribe(self, clip: AudioClip, *, language: str = "en") -> list[HeardWord]:
            text = self.engine.requests[-1].text.replace("N-n-no", "None on ill")
            return [HeardWord(w, i * 0.2, i * 0.2 + 0.2) for i, w in enumerate(text.split())]

    engine = VowelEngine(phonemes=phonemes)
    done = render_chapter(
        *build(f"N-n-no, said Wemyss, {LINE}."),
        Cast(),
        QUIET,
        engine=engine,
        sounds=None,
        recogniser=MumblesAttempts(engine),
        target=tmp_path / "one.flac",
        cache_dir=tmp_path / "cache",
        lexicon=Lexicon(sounds={"Wemyss": "wiːmz"}),
    )
    first, second = engine.requests
    assert first.text.startswith("N-n-no, said Wemyss")
    assert [first.text[s.start : s.end] for s in first.sounds] == ["N-n", "Wemyss"]
    assert second.text.startswith("no, said Wemyss")
    assert [second.text[s.start : s.end] for s in second.sounds] == ["Wemyss"] * phonemes
    assert done.report.clips[0].attempts == 2
