"""What is heard when, what the player says about it, and where files may go."""

from pathlib import Path

import pytest
from window_builders import (
    canterville,
    canterville_chapters,
    canterville_scripts,
    chapter,
    clip,
    segment,
)

from recitara.contract.editing.lines import TextRange
from recitara.contract.projects import CheckCounts, OutputFile, StageState, TimelineEntry
from recitara.desktop.bridge.copying import copy_files
from recitara.desktop.model.following import Passage, heard_at, moment_of, passages
from recitara.desktop.model.listening import (
    beside_rate,
    chapter_note,
    check_summary,
    position_words,
    rate_choices,
)
from recitara.desktop.model.taking_away import band, folder_name
from recitara.domain.report import (
    ChapterReport,
    TranscriptCheck,
    Verdict,
    WordIssue,
    WordIssueKind,
)
from recitara.domain.settings import AudioFormat, OutputSettings
from recitara.ports import RecitaraError

STORM = "The storm raged all night long.  Nothing was seen of the ghost in the house, though."
WHOLE = segment(id="a", start=0, end=len(STORM))
LINE = TimelineEntry(segment_id="a", start_s=10, end_s=20)


def said(words: str, start: float, long: float, **changes):
    return clip(
        utterance_id=f"u{start}",
        segment_ids=("a",),
        expected=words,
        start_s=start,
        duration_s=long,
        **changes,
    )


def test_a_long_line_is_followed_clip_by_clip_as_it_was_recorded() -> None:
    clips = [
        said("Nothing was seen of the ghost in the house, though.", 13, 7),
        said("The storm raged all night long.", 10, 2),
    ]
    heard = passages([LINE], [WHOLE], STORM, clips)
    assert [(p.start_s, STORM[slice(*p.words)]) for p in heard] == [
        (10, "The storm raged all night long."),
        (13, "Nothing was seen of the ghost in the house, though."),
    ]
    assert STORM[slice(*heard_at(heard, STORM, 12.9))].startswith("The storm")
    assert STORM[slice(*heard_at(heard, STORM, 13))].startswith("Nothing")


def test_a_clip_is_found_although_the_book_breaks_its_lines_elsewhere() -> None:
    whole = "The storm raged all night long. Nothing was seen of the ghost in the house, though."
    (passage,) = passages([LINE], [WHOLE], STORM, [said(whole, 10.5, 9)])
    assert (passage.start_s, passage.words) == (10.5, TextRange(0, len(STORM)))


def test_clips_that_do_not_fit_the_text_are_no_guide() -> None:
    clips = [said("The storm raged all night long.", 10, 2), said("Something else.", 13, 7)]
    assert passages([LINE], [WHOLE], STORM, clips) == [Passage(10, 20, TextRange(0, len(STORM)))]


def test_a_line_that_is_no_longer_in_the_script_is_passed_over() -> None:
    gone = TimelineEntry(segment_id="gone", start_s=0, end_s=5)
    assert len(passages([gone, LINE], [WHOLE], STORM)) == 1
    assert heard_at([], STORM, 3) is None


def test_the_place_of_a_click_leads_to_its_sentence() -> None:
    text = "One line. " + "x" * 50 + ". The end of it all is here. " + "Then silence."
    heard = [
        Passage(1, 2, TextRange(0, 9)),
        Passage(3, 13, TextRange(10, len(text) - 13)),
        Passage(14, 15, TextRange(len(text) - 13, len(text))),
    ]
    assert moment_of(heard, text, 4) == 1
    assert moment_of(heard, text, 9) == 3  # The blank in front of it.
    assert 8 < moment_of(heard, text, text.index("end of")) < 10
    assert moment_of(heard, text, len(text) - 2) == 14
    assert moment_of(heard, text, len(text) + 5) is None


def test_every_moment_of_a_real_recording_leads_back_to_itself() -> None:
    recording = canterville()["recordings"][0]
    page, script = canterville_chapters()[0], canterville_scripts()[0]
    timeline = [TimelineEntry.model_validate(t) for t in recording["timeline"]]
    report = ChapterReport.model_validate(recording["report"])
    heard = passages(timeline, script.segments, page.text, report.clips)
    for second in range(3, int(report.duration_s), 7):
        words = heard_at(heard, page.text, second)
        moment = moment_of(heard, page.text, words.start)
        assert moment <= second + 0.01
        assert heard_at(heard, page.text, moment + 0.01) == words


def test_speeds_go_up_and_down_and_keep_one_that_was_set_elsewhere() -> None:
    assert (beside_rate(1.0, 1), beside_rate(1.0, -1)) == (1.1, 0.9)
    assert (beside_rate(2.0, 1), beside_rate(0.8, -1)) == (2.0, 0.8)
    assert beside_rate(1.3, 1) == 1.5
    assert {"value": 1.3, "text": "1.3 ×"} in rate_choices(1.3)


def test_a_chapter_says_how_long_it_is_and_what_is_to_hear() -> None:
    doubtful = chapter(
        0, has_audio=True, duration_s=590, stale=True, checks=CheckCounts(warnings=1, failed=1)
    )
    assert chapter_note(doubtful) == "10 min, 2 lines to hear, changed since"
    assert position_words(19.4, 590) == "0:19 of 9:50"


def test_the_comparison_is_summed_up_honestly() -> None:
    skipped = TranscriptCheck(verdict=Verdict.SKIPPED, match=0)
    missing = WordIssue(kind=WordIssueKind.MISSING, expected="so", word_index=2)
    fine, doubtful = clip(utterance_id="u1"), clip(missing, utterance_id="u2")

    def summary(*clips) -> str:
        return check_summary(ChapterReport(chapter=0, clips=clips))

    assert summary(fine) == "We listened to its only line. Every word is there."
    assert summary(fine, doubtful) == "We listened to all 2 lines. 1 line needs your ear."
    accepted = doubtful.model_copy(update={"accepted": True})
    assert summary(fine, accepted).endswith("You found the doubtful ones fine.")
    unheard = clip(
        transcript=skipped,
        audibility=fine.audibility.model_copy(update={"verdict": Verdict.SKIPPED}),
    )
    assert summary(unheard) == "This recording was not compared with the text."
    later = ChapterReport(chapter=0, clips=(unheard,), waits_for_check=True)
    assert check_summary(later) == (
        "This recording was not compared with the text. Once the listening model can be fetched, "
        "the page “Make” offers to do it."
    )


def output(*names: str) -> list[OutputFile]:
    return [
        OutputFile(name=name, path=f"/{name}", size=6_000_000, format=AudioFormat.MP3)
        for name in names
    ]


def test_the_band_says_what_there_is_and_what_is_missing() -> None:
    chapters = [chapter(0, has_audio=True), chapter(1), chapter(2, excluded=True)]
    both = OutputSettings(formats=(AudioFormat.MP3, AudioFormat.M4B))
    before = band([], chapters, StageState(), both)
    assert (before.ready, before.write) == (False, "Write MP3 and M4B files")
    assert before.text == (
        "As MP3 and M4B, for any player. 1 chapter is not recorded yet and will be missing."
    )
    after = band(output("1.mp3"), chapters[:1], StageState(done=True, stale=True), both)
    assert (after.title, after.text) == ("Your audiobook is ready", "1 file, 6 MB.")
    assert after.stale == "Something changed since these files were written."


def test_files_of_some_chapters_are_not_the_whole_book() -> None:
    chapters = [chapter(index, has_audio=index < 3) for index in range(4)]
    some = StageState(done=True, pending=(0, 1, 3))
    told = band(output("3.mp3"), chapters, some, OutputSettings())
    assert told.title == "A part of your audiobook is ready"
    assert told.text == "1 file, 6 MB. 1 chapter is not recorded yet and missing."
    assert told.stale == "2 more chapters are recorded and not in these files."
    assert told.write == "Write the files again"
    told = band(output("3.mp3"), chapters[:3], some, OutputSettings())
    assert (told.text, told.write) == ("1 file, 6 MB.", "Write all chapters")


@pytest.mark.parametrize(
    ("title", "name"),
    [
        ("Emma", "Emma"),
        ("Frankenstein; Or, The Modern Prometheus", "Frankenstein; Or, The Modern Prometheus"),
        ('What? / "Why": a <story>', "What Why a story"),
        ("...", "Audiobook"),
        ("x" * 300, "x" * 120),
    ],
)
def test_a_folder_can_be_named_after_any_book(title: str, name: str) -> None:
    assert folder_name(title) == name


def test_copies_get_a_folder_and_replace_older_ones(tmp_path: Path) -> None:
    source = tmp_path / "output"
    source.mkdir()
    files = [source / "1.mp3", source / "2.mp3"]
    for file in files:
        file.write_text("new")
    (tmp_path / "Emma").mkdir()
    (tmp_path / "Emma" / "1.mp3").write_text("old")
    told: list[int] = []
    assert copy_files(files, tmp_path, "Emma", told.append) == tmp_path / "Emma"
    assert sorted(f.name for f in (tmp_path / "Emma").iterdir()) == ["1.mp3", "2.mp3"]
    assert (tmp_path / "Emma" / "1.mp3").read_text() == "new"
    assert told == [0, 1]
    assert copy_files(files[:1], tmp_path, "Emma", told.append) == tmp_path


def test_copies_that_fail_say_why_and_leave_nothing_half_done(tmp_path: Path) -> None:
    source, target = tmp_path / "output", tmp_path / "stick"
    source.mkdir()
    target.mkdir()
    (source / "1.mp3").write_text("x")
    with pytest.raises(RecitaraError, match="in this folder already"):
        copy_files([source / "1.mp3"], source, "Emma", lambda _: None)
    with pytest.raises(RecitaraError, match="could not be copied"):
        copy_files([source / "gone.mp3"], target, "Emma", lambda _: None)
    assert list(target.iterdir()) == []
