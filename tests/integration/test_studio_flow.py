"""From a text file to finished files, with everything the user may do in between."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import soundfile
from studio_fakes import BOOK, ToneEngine, analyse_book, export_book, render_chapter, toolbox

from recitara.contract.errors import InvalidChangeError, NotFoundError, NotReadyError
from recitara.domain.book import BookMetadata
from recitara.domain.cast import Character
from recitara.domain.delivery import Delivery, Emotion
from recitara.domain.evidence import Attributed, Basis
from recitara.domain.settings import AudioFormat, OutputSettings, PauseSettings
from recitara.domain.voice import EngineVoice
from recitara.ports import EngineUnavailableError, RecitaraError
from recitara.project.studio import Studio


@pytest.fixture
def studio(make_studio) -> Studio:
    return make_studio(ToneEngine("tones"), ToneEngine("beeps"))


@pytest.fixture
def analysed(studio: Studio, book_file: Path) -> str:
    project_id = studio.intake.from_paths([book_file]).id
    studio.reading.analyse(project_id, provider="home")
    return project_id


@pytest.fixture
def rendered(studio: Studio, analysed: str) -> str:
    studio.production.render(analysed)
    return analysed


def hertz(character: Character, engine: str = "tones") -> object:
    return character.voices[engine].params["hz"]


# --- The straight way ----------------------------------------------------------------------


def test_a_book_goes_all_the_way_to_files(studio: Studio, book_file: Path) -> None:
    project = studio.intake.from_paths([book_file])
    assert project.id == "the-house"
    assert studio.details.get(project.id).stages.analysed.pending == (0, 1, 2)

    found = studio.reading.analyse(project.id, provider="home")
    assert (found.characters, found.model) == (3, "fake:model")
    assert not found.warnings

    outcome = studio.production.render(project.id)
    assert outcome.recorded == (0, 1, 2)
    assert (outcome.checks.passed, outcome.checks.failed) == (11, 1)
    assert "1 line may not say exactly" in outcome.warnings[0]
    assert soundfile.info(project.audio_path(0)).frames > 0

    exported = studio.publishing.export(project.id)
    assert exported.summary.startswith("Wrote 3 audio files with 3 chapters")
    assert not exported.warnings
    assert [f.chapter for f in studio.publishing.files(project.id)] == [0, 1, 2]
    credits = (project.output_dir / "credits.txt").read_text(encoding="utf-8")
    assert "Read by Tones" in credits
    assert credits.count("Wind") == 1
    # The page that states the licence, and the server the file came from, are not the same.
    assert "- Wind, by Ann, CC0, https://x.test/w (file downloaded from files.test)" in credits

    stages = studio.details.get(project.id).stages
    for stage in (stages.ingested, stages.analysed, stages.cast, stages.rendered, stages.exported):
        assert (stage.done, stage.stale, stage.message) == (True, False, "")


def credits_of(studio: Studio, book_file: Path) -> str:
    project = studio.intake.from_paths([book_file])
    studio.reading.analyse(project.id)
    studio.production.render(project.id)
    studio.publishing.export(project.id)
    return (project.output_dir / "credits.txt").read_text(encoding="utf-8")


def test_the_credits_say_what_the_terms_of_the_voices_ask_for(make_studio, book_file: Path) -> None:
    asked = "Voices from the Tone Corpus, under CC BY 4.0."
    assert f"\n\n{asked}\n" in credits_of(make_studio(ToneEngine(credit=asked)), book_file)


def test_everybody_who_read_is_named(make_studio, book_file: Path) -> None:
    corpus = "Voices from the Tone Corpus, under CC BY 4.0."
    studio = make_studio(ToneEngine(credit=corpus), ToneEngine("beeps", private_use=True))
    project = studio.intake.from_paths([book_file])
    studio.reading.analyse(project.id)
    studio.production.render(project.id, chapters=[0])
    studio.details.update(project.id, settings={"engine": "beeps"})
    studio.production.render(project.id, chapters=[1, 2])
    studio.publishing.export(project.id)
    text = (project.output_dir / "credits.txt").read_text(encoding="utf-8")
    assert "Read by Tones and Beeps, produced" in text
    assert corpus in text
    assert "The voices of Beeps are for private listening." in text
    # Only who can be heard: one chapter by itself has one reader.
    studio.publishing.export(project.id, chapters=[0])
    text = (project.output_dir / "credits.txt").read_text(encoding="utf-8")
    assert "Read by Tones, produced" in text
    assert "Beeps" not in text


def test_files_say_where_the_text_came_from_unless_told_not_to(
    make_studio, book_file: Path
) -> None:
    told: list[str] = []

    def export(metadata: BookMetadata, *given, **named) -> list[Path]:
        told.append(metadata.source_url)
        return export_book(metadata, *given, **named)

    studio = make_studio(export_book=export)
    project = studio.intake.from_paths([book_file])
    book = project.book()
    metadata = book.metadata.model_copy(update={"source_url": "https://www.gutenberg.org/ebooks/9"})
    project.save_book(book.model_copy(update={"metadata": metadata}))
    studio.reading.analyse(project.id)
    studio.production.render(project.id)
    studio.publishing.export(project.id)
    credits = project.output_dir / "credits.txt"
    assert f"Text: {metadata.source_url}\n" in credits.read_text(encoding="utf-8")
    studio.details.update(project.id, settings={"output": {"name_source": False}})
    assert studio.details.get(project.id).stages.exported.stale
    studio.publishing.export(project.id)
    assert "gutenberg" not in credits.read_text(encoding="utf-8")
    assert told == [metadata.source_url, ""]
    assert studio.details.get(project.id).metadata.source_url == metadata.source_url


def test_the_credits_warn_of_voices_that_are_for_oneself(make_studio, book_file: Path) -> None:
    text = credits_of(make_studio(ToneEngine(private_use=True)), book_file)
    assert "For private listening. MIT" in text


def test_voices_that_ask_for_nothing_get_no_line(studio: Studio, book_file: Path) -> None:
    text = credits_of(studio, book_file)
    assert "Corpus" not in text
    assert "private" not in text


@pytest.mark.parametrize(("before", "after"), [(-1, 2**32 - 1), (2**40 + 7, 7), (7, 7)])
def test_a_book_with_a_seed_of_any_size_opens(
    studio: Studio, book_file: Path, before: int, after: int
) -> None:
    project = studio.intake.from_paths([book_file])
    file = project.root / "project.json"
    kept = json.loads(file.read_text(encoding="utf-8"))
    kept["settings"]["seed"] = before
    file.write_text(json.dumps(kept), encoding="utf-8")
    assert studio.details.get(project.id).settings.seed == after


def test_steps_out_of_order_say_what_is_missing(studio: Studio, book_file: Path) -> None:
    project_id = studio.intake.from_paths([book_file]).id
    with pytest.raises(NotReadyError, match="Analyse the book first"):
        studio.casts.get(project_id)
    with pytest.raises(NotReadyError, match="Chapter 1 has not been analysed"):
        studio.production.render(project_id)
    studio.reading.analyse(project_id)
    studio.production.render(project_id, chapters=[0])
    with pytest.raises(NotReadyError, match="2 chapters not recorded yet, starting with “The Win"):
        studio.publishing.export(project_id)
    assert studio.publishing.export(project_id, chapters=[0]).duration_s > 0


def test_reading_without_a_model_is_possible_but_said(studio: Studio, book_file: Path) -> None:
    project_id = studio.intake.from_paths([book_file]).id
    outcome = studio.reading.analyse(project_id)
    assert "No language model" in outcome.warnings[0]


def test_single_chapters_can_be_analysed_and_the_rest_later(
    studio: Studio, book_file: Path
) -> None:
    project_id = studio.intake.from_paths([book_file]).id
    studio.reading.analyse(project_id, chapters=[0])
    stage = studio.details.get(project_id).stages.analysed
    assert (stage.done, stage.stale, stage.pending) == (False, True, (1, 2))
    assert stage.message == "2 chapters have not been analysed yet."


def test_lines_are_counted_over_all_chapters_that_will_be_heard(
    studio: Studio, book_file: Path
) -> None:
    project_id = studio.intake.from_paths([book_file]).id

    def counts() -> dict[str, int]:
        return {c.id: c.line_count for c in studio.casts.get(project_id).characters}

    studio.reading.analyse(project_id)
    everything = counts()
    studio.reading.analyse(project_id, chapters=[1])
    assert counts() == everything
    studio.details.update_chapter(project_id, 0, excluded=True)
    studio.reading.analyse(project_id)
    assert 0 < counts()["narrator"] < everything["narrator"]


# --- What needs recording again --------------------------------------------------------------


def test_unchanged_chapters_are_not_recorded_again(studio: Studio, rendered: str) -> None:
    outcome = studio.production.render(rendered)
    assert outcome.recorded == ()
    assert outcome.unchanged == (0, 1, 2)
    assert "up to date" in outcome.summary
    assert studio.production.render(rendered, chapters=[1], force=True).recorded == (1,)


def test_a_new_voice_only_outdates_the_chapters_it_speaks_in(studio: Studio, rendered: str) -> None:
    studio.casts.recast(rendered, "tom")
    stage = studio.details.get(rendered).stages.rendered
    assert (stage.done, stage.stale, stage.pending) == (True, True, (0,))
    assert stage.message == "1 chapter needs re-recording."
    assert [c.stale for c in studio.details.chapters(rendered)] == [True, False, False]
    assert studio.production.render(rendered).recorded == (0,)


def test_what_cannot_be_heard_outdates_nothing(studio: Studio, rendered: str) -> None:
    alice = studio.casts.get(rendered).get("alice")
    assert alice is not None
    studio.casts.replace_character(rendered, alice.model_copy(update={"summary": "Curious."}))
    segment = studio.scripts.get(rendered, 0).segments[1]
    studio.scripts.update_segment(rendered, 0, segment.id, speaker=segment.speaker)
    studio.details.update(rendered, settings={"output": {"bitrate_kbps": 192}})
    stages = studio.details.get(rendered).stages
    assert not stages.rendered.stale


def test_an_edited_script_file_is_noticed_without_being_told(studio: Studio, rendered: str) -> None:
    file = studio.store.open(rendered).root / "script" / "ch-002.json"
    file.write_text(file.read_text().replace('"speaker": "alice"', '"speaker": "tom"'))
    assert studio.details.get(rendered).stages.rendered.pending == (1,)


def test_pronunciations_reach_the_voice_and_outdate_the_audio(make_studio, book_file) -> None:
    engine = ToneEngine()
    studio = make_studio(engine)
    project_id = studio.intake.from_paths([book_file]).id
    studio.reading.analyse(project_id)
    studio.production.render(project_id)
    studio.details.set_pronunciations(project_id, {"garden": "gahrden", " ": "x"})
    assert studio.details.get(project_id).stages.rendered.stale
    studio.production.render(project_id, chapters=[1])
    assert any("gahrden" in request.text for request in engine.said)


def test_an_edit_during_the_recording_is_not_lost(make_studio, book_file: Path) -> None:
    def edit_meanwhile(chapter, script, *args, **kwargs):
        if chapter.index == 0:
            studio.scripts.update_segment(project_id, 0, script.segments[1].id, speaker="tom")
        return render_chapter(chapter, script, *args, **kwargs)

    studio = make_studio(render_chapter=edit_meanwhile)
    project_id = studio.intake.from_paths([book_file]).id
    studio.reading.analyse(project_id)
    studio.production.render(project_id)
    assert studio.scripts.get(project_id, 0).segments[1].speaker == "tom"
    assert studio.details.get(project_id).stages.rendered.pending == (0,)


def test_finished_chapters_survive_a_failure_and_old_audio_stays_until_then(
    make_studio, book_file: Path
) -> None:
    broken = False

    def fragile(chapter, *args, target, **kwargs):
        if broken and chapter.index == 1:
            target.write_bytes(b"half a file")
            raise RecitaraError("The voice broke.")
        return render_chapter(chapter, *args, target=target, **kwargs)

    studio = make_studio(render_chapter=fragile)
    project = studio.intake.from_paths([book_file])
    studio.reading.analyse(project.id)
    studio.production.render(project.id)
    before = project.audio_path(1).read_bytes()
    broken = True
    with pytest.raises(RecitaraError, match="voice broke"):
        studio.production.render(project.id, force=True)
    assert project.audio_path(1).read_bytes() == before
    assert not list(project.audio_path(1).parent.glob(".new-*"))
    broken = False
    assert studio.production.render(project.id).recorded == ()


# --- Voices and engines ----------------------------------------------------------------------


def test_switching_the_engine_gives_new_voices_and_keeps_the_old(
    studio: Studio, rendered: str
) -> None:
    before = studio.casts.get(rendered)
    detail = studio.details.update(rendered, settings={"engine": "beeps"})
    assert detail.engine == "beeps"
    assert detail.settings.seed == 7
    after = studio.casts.get(rendered)
    for character in after.characters:
        assert set(character.voices) == {"tones", "beeps"}
        assert hertz(character) == hertz(before.get(character.id) or character)
    assert detail.stages.rendered.pending == (0, 1, 2)
    back = studio.details.update(rendered, settings={"engine": "tones"})
    assert not back.stages.rendered.stale


def test_an_engine_can_be_chosen_before_it_is_installed(make_studio, book_file: Path) -> None:
    later = ToneEngine("later")
    later.available = False
    studio = make_studio(ToneEngine("tones"), later)
    project_id = studio.intake.from_paths([book_file]).id
    studio.reading.analyse(project_id)
    detail = studio.details.update(project_id, settings={"engine": "later"})
    assert not detail.stages.cast.done
    with pytest.raises(EngineUnavailableError, match=r"not installed\. Run: recitara engines"):
        studio.production.render(project_id)
    later.available = True
    studio.production.render(project_id)
    assert studio.details.get(project_id).stages.cast.done


def test_the_first_recording_downloads_voices_that_only_lack_their_files(
    make_studio, book_file: Path
) -> None:
    good, robot = ToneEngine("good"), ToneEngine("robot")
    good.available, good.is_only_a_download_away = False, True
    studio = make_studio(good, robot)
    project_id = studio.intake.from_paths([book_file]).id
    studio.reading.analyse(project_id)
    assert studio.details.get(project_id).stages.cast.done, "nobody has to speak for that"
    speaker = studio.casts.get(project_id).characters[0].id
    with pytest.raises(EngineUnavailableError, match="The voices of Good are not on this"):
        studio.listening.audition(project_id, speaker)
    studio.production.check_ready(project_id)
    assert not good.available, "only a recording takes that long"

    heard: list[str] = []
    progress = SimpleNamespace(update=lambda stage, *_: heard.append(stage))
    studio.production.render(project_id, progress=progress)

    assert heard[0] == "download"
    assert studio.details.get(project_id).engine == "good"
    assert not robot.said


def test_auto_stays_with_the_engine_the_book_was_begun_with(make_studio, book_file) -> None:
    better, first = ToneEngine("better"), ToneEngine("first")
    better.available = False
    studio = make_studio(better, first)
    project_id = studio.intake.from_paths([book_file]).id
    studio.reading.analyse(project_id)
    studio.production.render(project_id)
    better.available = True
    assert studio.production.render(project_id).recorded == ()
    assert studio.details.get(project_id).engine == "first"


def test_a_german_book_is_read_by_an_engine_that_speaks_german(make_studio, book_file) -> None:
    studio = make_studio(ToneEngine("english"), ToneEngine("german", languages=("de",)))
    project_id = studio.intake.from_paths([book_file]).id
    studio.details.update(project_id, settings={"language": "de", "engine": "english"})
    studio.reading.analyse(project_id)
    with pytest.raises(EngineUnavailableError, match="cannot read this language"):
        studio.production.render(project_id)
    studio.details.update(project_id, settings={"engine": "auto"})
    studio.production.render(project_id)
    assert studio.details.get(project_id).engine == "german"


def test_an_analysis_is_kept_even_if_nobody_can_speak_yet(make_studio, book_file) -> None:
    engine = ToneEngine()
    engine.available = False
    studio = make_studio(engine)
    project_id = studio.intake.from_paths([book_file]).id
    outcome = studio.reading.analyse(project_id, provider="home")
    assert "Nobody has a voice yet. No speech engine is installed." in outcome.warnings[0]
    stages = studio.details.get(project_id).stages
    assert (stages.analysed.done, stages.cast.done) == (True, False)


def test_recasting_changes_one_voice_each_time_and_respects_the_lock(
    studio: Studio, analysed: str
) -> None:
    before = studio.casts.get(analysed)
    heard = [hertz(before.get("tom") or before.characters[0])]
    for _ in range(3):
        heard.append(hertz(studio.casts.recast(analysed, "tom")))
    assert len(set(heard)) == 4
    after = studio.casts.get(analysed)
    assert after.get("alice") == before.get("alice")
    tom = after.get("tom")
    assert tom is not None
    studio.casts.replace_character(analysed, tom.model_copy(update={"voice_locked": True}))
    with pytest.raises(InvalidChangeError, match="voice of Tom is locked"):
        studio.casts.recast(analysed, "tom")


# --- Editing the cast -------------------------------------------------------------------------


def test_picking_a_voice_by_hand_locks_it_and_marks_edits_as_the_users(
    studio: Studio, analysed: str
) -> None:
    alice = studio.casts.get(analysed).get("alice")
    assert alice is not None
    picked = EngineVoice(engine="tones", params={"hz": 999})
    design = alice.design.model_copy(update={"age": Attributed(value=11, basis=Basis.INFERRED)})
    stored = studio.casts.replace_character(
        analysed, alice.model_copy(update={"voices": {"tones": picked}, "design": design})
    )
    assert stored.voice_locked
    assert stored.design.age.basis is Basis.USER
    assert stored.design.gender.basis is Basis.DOCUMENTED
    studio.reading.analyse(analysed)
    again = studio.casts.get(analysed).get("alice")
    assert again is not None
    assert (hertz(again), again.design.age.value) == (999, 11)


def test_merging_hands_over_every_line(studio: Studio, analysed: str) -> None:
    lines = sum(s.speaker == "alice" for n in (0, 1) for s in _segments(studio, analysed, n))
    cast = studio.casts.merge(analysed, keep="tom", absorb="alice")
    assert cast.get("alice") is None
    tom = cast.get("tom")
    assert tom is not None
    assert tom.aliases == ("Alice",)
    speakers = [s.speaker for n in (0, 1) for s in _segments(studio, analysed, n)]
    assert "alice" not in speakers
    assert speakers.count("tom") == lines + 1
    studio.production.render(analysed)


def _segments(studio: Studio, project_id: str, chapter: int):
    return studio.scripts.get(project_id, chapter).segments


@pytest.mark.parametrize(
    ("keep", "absorb", "message"),
    [
        ("tom", "narrator", "narrator cannot be absorbed"),
        ("tom", "tom", "two different"),
        ("tom", "ghost", "no character “ghost”"),
    ],
)
def test_impossible_merges_are_refused(
    studio: Studio, analysed: str, keep: str, absorb: str, message: str
) -> None:
    before = studio.casts.get(analysed)
    with pytest.raises(RecitaraError, match=message):
        studio.casts.merge(analysed, keep=keep, absorb=absorb)
    assert studio.casts.get(analysed) == before


def test_a_recast_tries_on_if_the_dice_fall_on_the_same_voice(make_studio, book_file) -> None:
    class FewVoices(ToneEngine):
        def cast_voice(self, design, *, taken=(), seed: int = 0) -> EngineVoice:
            hertz = {7: 100, 8: 100, 9: 100, 10: 300}.get(seed, 200)
            return EngineVoice(engine="tones", params={"hz": hertz})

    studio = make_studio(FewVoices())
    project_id = studio.intake.from_paths([book_file]).id
    studio.reading.analyse(project_id)
    assert hertz(studio.casts.recast(project_id, "tom")) == 300
    assert hertz(studio.casts.recast(project_id, "tom")) == 200


def test_somebody_with_lines_cannot_be_removed(studio: Studio, analysed: str) -> None:
    cast = studio.casts.get(analysed)
    without = tuple(c for c in cast.characters if c.id != "tom")
    with pytest.raises(InvalidChangeError, match="“tom” still has lines"):
        studio.casts.replace(analysed, cast.model_copy(update={"characters": without}))


def test_a_cast_moves_to_the_next_book_with_and_without_its_voices(
    studio: Studio, analysed: str, tmp_path: Path
) -> None:
    alice = studio.casts.get(analysed).get("alice")
    tom = studio.casts.recast(analysed, "tom")
    assert alice is not None
    alice = studio.casts.recast(analysed, "alice")
    studio.casts.replace_character(analysed, tom.model_copy(update={"reuse_voice": False}))
    sequel = tmp_path / "Sequel.txt"
    sequel.write_text(BOOK, encoding="utf-8")
    second = studio.intake.from_paths([sequel]).id
    report = studio.casts.import_project(second, analysed)  # Before the analysis.
    assert {e.character_id: e.action.value for e in report.entries}["tom"] == "new_voice"
    studio.reading.analyse(second)
    cast = studio.casts.get(second)
    assert hertz(cast.get("alice") or tom) == hertz(alice)
    assert hertz(cast.get("tom") or alice) != hertz(tom)


# --- Editing the script ------------------------------------------------------------------------


def test_a_script_that_drops_a_word_is_refused(studio: Studio, analysed: str) -> None:
    script = studio.scripts.get(analysed, 0)
    first = script.segments[1]
    shorter = first.model_copy(update={"end": first.end - 3})
    broken = script.model_copy(
        update={"segments": (script.segments[0], shorter, *script.segments[2:])}
    )
    with pytest.raises(InvalidChangeError, match="no longer be read word for word"):
        studio.scripts.replace(analysed, broken)
    assert studio.scripts.get(analysed, 0) == script


def test_a_line_can_be_given_to_somebody_else_but_not_to_a_stranger(
    studio: Studio, analysed: str
) -> None:
    line = studio.scripts.get(analysed, 0).segments[1]
    changed = studio.scripts.update_segment(
        analysed, 0, line.id, speaker="tom", delivery=Delivery(emotion=Emotion.AFRAID)
    ).part
    assert (changed.speaker_basis, changed.delivery.basis) == (Basis.USER, Basis.USER)
    with pytest.raises(InvalidChangeError, match="no character “ghost”"):
        studio.scripts.update_segment(analysed, 0, line.id, speaker="ghost")
    with pytest.raises(NotFoundError, match="no line “c9”"):
        studio.scripts.update_segment(analysed, 0, "c9", speaker="tom")


def test_the_cast_counts_a_line_for_whoever_got_it(studio: Studio, analysed: str) -> None:
    def lines() -> dict[str, int]:
        return {c.id: c.line_count for c in studio.casts.get(analysed).characters}

    before = lines()
    line = studio.scripts.get(analysed, 0).segments[1]
    other = next(name for name in before if name != line.speaker)

    studio.scripts.update_segment(analysed, 0, line.id, speaker=other)

    moved = {line.speaker: before[line.speaker] - 1, other: before[other] + 1}
    assert lines() == before | moved


def test_a_retake_outdates_its_chapter_and_survives_a_new_analysis(
    studio: Studio, rendered: str
) -> None:
    line = studio.scripts.get(rendered, 0).segments[1]

    assert studio.scripts.retake(rendered, 0, line.id).part.take == 1
    assert studio.production.render(rendered).recorded == (0,)
    studio.reading.analyse(rendered)

    kept = next(s for s in studio.scripts.get(rendered, 0).segments if s.start == line.start)
    assert kept.take == 1


def test_uncertain_lines_are_counted_until_somebody_confirms_them(
    studio: Studio, analysed: str
) -> None:
    assert [c.lines_to_check for c in studio.details.chapters(analysed)] == [1, 0, 0]
    assert studio.details.all()[0].lines_to_check == 1
    line = next(s for s in _segments(studio, analysed, 0) if s.speaker == "tom")
    studio.scripts.update_segment(analysed, 0, line.id, speaker="tom")
    assert studio.details.all()[0].lines_to_check == 0


def test_a_new_analysis_keeps_what_the_user_decided(studio: Studio, analysed: str) -> None:
    line = studio.scripts.get(analysed, 0).segments[1]
    studio.scripts.update_segment(analysed, 0, line.id, speaker="tom")
    studio.reading.analyse(analysed, provider="home")
    segments = studio.scripts.get(analysed, 0).segments
    assert segments[1].speaker == "tom"
    assert segments[-1].speaker_basis is Basis.INFERRED


def test_edits_made_while_the_analysis_runs_win(make_studio, book_file: Path) -> None:
    busy = False

    def slow(book, model, **options):
        result = analyse_book(book, model, **options)
        if busy:
            alice = studio.casts.get(project_id).get("alice")
            assert alice is not None
            renamed = alice.model_copy(update={"name": "Alice Liddell"})
            studio.casts.replace_character(project_id, renamed)
            line = studio.scripts.get(project_id, 0).segments[1]
            studio.scripts.update_segment(project_id, 0, line.id, speaker="tom")
        return result

    studio = make_studio(analyse_book=slow)
    project_id = studio.intake.from_paths([book_file]).id
    studio.reading.analyse(project_id)
    busy = True
    studio.reading.analyse(project_id)
    alice = studio.casts.get(project_id).get("alice")
    assert alice is not None
    assert alice.name == "Alice Liddell"
    assert studio.scripts.get(project_id, 0).segments[1].speaker == "tom"


# --- Listening --------------------------------------------------------------------------------


def test_an_audition_uses_the_characters_own_words_or_the_given_ones(
    make_studio, book_file: Path
) -> None:
    engine = ToneEngine()
    studio = make_studio(engine)
    project_id = studio.intake.from_paths([book_file]).id
    studio.reading.analyse(project_id)
    studio.details.update(project_id, settings={"cast_mode": "single_reader"})
    audition = studio.listening.audition(project_id, "tom")
    assert audition.clip.duration_s > 0
    assert audition.text == engine.said[-1].text == '"Only the wind,"'
    tom = studio.casts.get(project_id).get("tom")
    assert tom is not None
    assert engine.said[-1].voice == tom.voices["tones"]
    shout = Delivery(emotion=Emotion.ANGRY)
    studio.listening.audition(project_id, "tom", text="Come here!", delivery=shout)
    assert (engine.said[-1].text, engine.said[-1].delivery) == ("Come here!", shout)
    with pytest.raises(NotFoundError, match="Tom has no phase 4"):
        studio.listening.audition(project_id, "tom", phase=4)


def test_one_line_sounds_as_in_the_chapter(make_studio, book_file: Path) -> None:
    engine = ToneEngine()
    studio = make_studio(engine)
    project_id = studio.intake.from_paths([book_file]).id
    studio.reading.analyse(project_id)
    line = studio.scripts.get(project_id, 0).segments[1]
    studio.listening.preview(project_id, 0, line.id)
    preview = engine.said[-1]
    studio.production.render(project_id, chapters=[0])
    assert preview in engine.said[1:]


# --- Metadata, chapters, export ----------------------------------------------------------------


def test_settings_are_patched_deeply_and_checked(studio: Studio, analysed: str) -> None:
    detail = studio.details.update(
        analysed,
        metadata={"author": "Somebody"},
        settings={"pauses": {"sentence": 0.5}, "soundscape": {"enabled": False}},
    )
    assert detail.metadata.title == "The House"
    assert detail.settings.pauses.sentence == 0.5
    assert detail.settings.pauses.paragraph == PauseSettings().paragraph
    with pytest.raises(InvalidChangeError, match=r"pauses.sentence: .*less than or equal to 5"):
        studio.details.update(analysed, settings={"pauses": {"sentence": 50}})


def test_left_out_chapters_are_omissions_and_not_exported(studio: Studio, rendered: str) -> None:
    studio.details.update_chapter(rendered, 1, excluded=True)
    omitted = studio.details.omissions(rendered)[-1]
    assert omitted.reason.value == "excluded_by_user"
    assert omitted.text.startswith("The Window")
    studio.publishing.export(rendered)
    assert [f.chapter for f in studio.publishing.files(rendered)] == [0, 2]
    studio.details.update_chapter(rendered, 0, excluded=True)
    with pytest.raises(InvalidChangeError, match="At least one chapter"):
        studio.details.update_chapter(rendered, 2, excluded=True)


def test_a_chapter_title_is_a_label_and_the_text_stays(studio: Studio, rendered: str) -> None:
    text = studio.store.open(rendered).chapter(0).text
    info = studio.details.update_chapter(rendered, 0, title="Chapter One")
    assert (info.title, info.stale) == ("Chapter One", False)
    assert studio.store.open(rendered).chapter(0).text == text


def test_a_new_export_replaces_its_own_format_only(studio: Studio, rendered: str) -> None:
    both = OutputSettings(formats=(AudioFormat.MP3, AudioFormat.M4B))
    studio.publishing.export(rendered, output=both)
    assert studio.details.get(rendered).settings.output == both
    studio.details.update_chapter(rendered, 0, title="One")
    assert studio.details.get(rendered).stages.exported.stale
    studio.publishing.export(rendered, output=OutputSettings())
    files = {f.name: f.chapter for f in studio.publishing.files(rendered)}
    assert files == {
        "01 - One.mp3": 0,
        "02 - The Window.mp3": 1,
        "03 - The Roof.mp3": 2,
        "The House.m4b": None,
    }


def test_exporting_outdated_chapters_is_allowed_but_said(studio: Studio, rendered: str) -> None:
    studio.casts.recast(rendered, "alice")
    outcome = studio.publishing.export(rendered)
    assert outcome.warnings == ("2 chapters changed since the recording was made.",)


def test_a_missing_recogniser_is_reported_as_unchecked(make_studio, book_file: Path) -> None:
    studio = make_studio(create_recogniser=lambda name: None)
    project_id = studio.intake.from_paths([book_file]).id
    studio.reading.analyse(project_id)
    outcome = studio.production.render(project_id)
    assert "words were not compared" in " ".join(outcome.warnings)
    assert (outcome.checks.passed, outcome.checks.skipped) == (0, 12)


def test_real_tools_are_the_default() -> None:
    from recitara import render
    from recitara.project.toolbox import Toolbox

    assert Toolbox().render_chapter is render.render_chapter
    assert toolbox().render_chapter is render_chapter
