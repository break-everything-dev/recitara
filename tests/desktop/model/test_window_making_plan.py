"""What the one button leads to, and which files come out."""

import pytest
from window_builders import START, chapter, engine, stages

from recitara.contract.downloads import Announcement, Download
from recitara.contract.projects import (
    AnalysisRecord,
    OutputFile,
    ProjectDetail,
    StageState,
)
from recitara.desktop.model.changes import merged
from recitara.desktop.model.engines import obstacle
from recitara.desktop.model.making import (
    Need,
    button,
    chapter_state,
    doubts,
    fetched_first,
    fetched_in_short,
    plan_of,
    single_steps,
    summary,
    way,
)
from recitara.desktop.model.output import format_choices, qualities, resolutions, with_format
from recitara.domain.book import BookMetadata
from recitara.domain.settings import (
    AudioFormat,
    CastMode,
    OutputSettings,
    ProductionSettings,
    SoundscapeSettings,
)

ENGINES = [engine("chatterbox", available=False), engine("kokoro", automatic=True)]


def project(*, exported: StageState | None = None, **changes) -> ProjectDetail:
    done = stages(analysed=True).model_copy(update={"exported": exported or StageState()})
    values = {
        "id": "book",
        "metadata": BookMetadata(title="A Book"),
        "settings": ProductionSettings(),
        "stages": done,
        "engine": "",
        "words": 3000,
        "chapters": 3,
        "created_at": START,
        "updated_at": START,
        "has_cover": False,
        "source_files": (),
        "passed_over": (),
        "warnings": (),
        "output_folder": "/out",
    }
    return ProjectDetail(**{**values, **changes})


def recorded(index: int, **changes):
    return chapter(index, has_audio=True, duration_s=400, **changes)


def test_a_book_nobody_has_read_is_read_recorded_and_written() -> None:
    plan = plan_of(project(), [chapter(0, has_script=False), chapter(1, has_script=False)])
    assert (plan.need, button(plan)) == (Need.READING, "Make the audiobook")
    assert way(plan, (AudioFormat.MP3, AudioFormat.M4B)) == (
        "First the book is read, to find out who speaks and how. Then it is recorded, and "
        "written as MP3 and M4B files."
    )


def test_voices_that_are_downloaded_first_do_not_stand_in_the_way() -> None:
    good = engine(
        "kokoro", available=False, fetched_when_needed=True, automatic=True, download_mb=354
    )
    engines = [good, engine("flite", automatic=True)]
    plan = plan_of(project(), [chapter(0)])
    assert "spoken by Kokoro" in summary(plan, ProductionSettings(), engines)
    assert obstacle(good) == ""
    assert way(plan, (AudioFormat.MP3,)) == "After that it is written as MP3 files."


def test_everything_that_is_fetched_first_is_named_with_its_size_and_its_origin() -> None:
    ears = Download(
        id="listening", name="the listening model", size_mb=148, hosts=("huggingface.co",)
    )
    sounds = Download(
        id="sounds",
        name="background sounds",
        size_mb=12,
        hosts=("huggingface.co", "upload.wikimedia.org"),
        at_most=True,
    )
    coming = Announcement(downloads=(ears, sounds))
    assert fetched_first(coming) == [
        "The listening model, 148 MB from huggingface.co",
        "Background sounds, up to 12 MB from huggingface.co and upload.wikimedia.org",
    ]
    assert fetched_in_short(coming) == (
        "Downloads first: the listening model (148 MB from huggingface.co) and background sounds "
        "(up to 12 MB from huggingface.co and upload.wikimedia.org)."
    )
    assert fetched_first(None) == []
    assert fetched_in_short(Announcement()) == ""


def test_a_recording_nobody_could_check_can_be_checked_later() -> None:
    plan = plan_of(project(), [recorded(0, waits_for_check=True), recorded(1)])
    assert (plan.need, button(plan)) == (Need.CHECKING, "Check the recording")
    assert summary(plan, ProductionSettings(), ENGINES) == (
        "1 chapter recorded, but not compared with the text yet. Now that can be done. Only "
        "lines that are not right are spoken again."
    )
    # As long as something has to be recorded, that comes first and listens as well.
    assert plan_of(project(), [recorded(0, waits_for_check=True), chapter(1)]).need is (
        Need.RECORDING
    )


def test_the_button_says_whether_it_begins_or_goes_on() -> None:
    assert button(plan_of(project(), [chapter(0), chapter(1)])) == "Make the audiobook"
    assert button(plan_of(project(), [recorded(0), chapter(1)])) == "Finish the audiobook"
    mixing = plan_of(project(), [recorded(0), recorded(1, stale=True, remix_only=True)])
    assert button(mixing) == "Put it together again"
    assert "Nothing is spoken anew" in summary(mixing, ProductionSettings(), [])


def test_chapters_that_are_left_out_do_not_count() -> None:
    chapters = [recorded(0), chapter(1, excluded=True, has_script=False)]
    assert plan_of(project(), chapters).need is Need.FILES
    ready = project(exported=StageState(done=True))
    done = plan_of(ready, chapters)
    assert (done.need, button(done)) == (Need.NOTHING, "")
    old = project(exported=StageState(done=True, stale=True))
    assert button(plan_of(old, chapters)) == "Write the files"
    tried = project(exported=StageState(done=True, pending=(1,)))
    assert button(plan_of(tried, [recorded(0), recorded(1)])) == "Write the files"


def test_the_choices_are_said_in_one_breath() -> None:
    plan = plan_of(project(), [chapter(0, words=1550)])
    alone = ProductionSettings(
        cast_mode=CastMode.SINGLE_READER, soundscape=SoundscapeSettings(enabled=False)
    )
    assert summary(plan, ProductionSettings(), ENGINES) == (
        "1 chapter, about 10 min, full cast, dramatic, with background sounds, spoken by Kokoro."
    )
    assert summary(plan, alone, []) == (
        "1 chapter, about 10 min, single reader, dramatic, without background sounds."
    )


def test_doubtful_lines_are_mentioned_only_while_it_matters() -> None:
    assert doubts(plan_of(project(), [chapter(0, lines_to_check=3)])) == 3
    assert doubts(plan_of(project(), [recorded(0, lines_to_check=3)])) == 0


@pytest.mark.parametrize(
    ("state", "live", "said"),
    [
        (chapter(0), False, ("Chapter 1", "circle-dashed", "", False)),
        (chapter(0), True, ("Chapter 1", "", "recording now", False)),
        (recorded(0), False, ("Chapter 1", "circle-check", "7 min", True)),
        (recorded(0, stale=True), False, ("Chapter 1", "refresh-cw", "changed since", False)),
    ],
)
def test_every_chapter_says_what_it_still_needs(state, live, said) -> None:
    assert chapter_state(state, live=live) == said


def test_the_single_steps_offer_only_what_can_be_done_now() -> None:
    unread = plan_of(project(), [chapter(0, has_script=False)])
    assert [s.action for s in single_steps(unread, project(), [])] == [
        "Go to the first reading",
        "",
        "",
    ]
    read = project(analysis=AnalysisRecord(model="home:small", finished_at=START))
    halfway = single_steps(plan_of(read, [recorded(0), chapter(1)]), read, [])
    assert [(s.status, s.action) for s in halfway] == [
        ("Read with home:small", ""),
        ("1 of 2 chapters recorded", "Only record"),
        ("Not written yet", "Only write the files"),
    ]
    files = [OutputFile(name="1.mp3", path="/1.mp3", size=4_000_000, format=AudioFormat.MP3)]
    stale = project(exported=StageState(done=True, stale=True))
    written = single_steps(plan_of(stale, [recorded(0)]), stale, files)[-1]
    assert written.status == "1 file, 4 MB, but something changed since"
    assert written.action == "Write them again"


def test_the_last_format_cannot_be_taken_away() -> None:
    both = OutputSettings(formats=(AudioFormat.MP3, AudioFormat.M4B))
    alone = OutputSettings(formats=with_format(both, AudioFormat.MP3, on=False))
    assert alone.formats == (AudioFormat.M4B,)
    assert with_format(alone, AudioFormat.M4B, on=False) == (AudioFormat.M4B,)
    fixed = {c["format"]: c["fixed"] for c in format_choices(alone, common=True)}
    assert fixed == {"mp3": False, "m4b": True}


def test_settings_made_elsewhere_show_among_the_choices() -> None:
    own = OutputSettings(bitrate_kbps=256, sample_rate=48000, bit_depth=16)
    assert {"value": 256, "text": "Your own setting, 256 kbit/s"} in qualities(own)
    assert {"value": "48000/16", "text": "Your own setting, 48 kHz and 16 bit"} in resolutions(own)
    assert len(resolutions(OutputSettings())) == 4


def test_a_change_leaves_alone_what_it_does_not_name() -> None:
    before = ProductionSettings(soundscape=SoundscapeSettings(bed_level=0.2, cue_level=0.9))
    patch = ProductionSettings.model_validate({"soundscape": {"bed_level": 0.1}})
    after = merged(before, patch)
    assert (after.soundscape.bed_level, after.soundscape.cue_level) == (0.1, 0.9)
    assert after.model_copy(update={"soundscape": before.soundscape}) == before


def test_the_usual_format_says_how_many_files_there_will_be() -> None:
    def about(**output) -> str:
        return format_choices(OutputSettings(**output), common=True)[0]["about"]

    assert about() == "Plays everywhere. One file per chapter."
    assert about(one_file_per_chapter=False) == "Plays everywhere. One file for the book."
