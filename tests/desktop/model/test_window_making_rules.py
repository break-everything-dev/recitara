"""Engines, jobs, files, covers, and what comes next for a book."""

from datetime import timedelta
from pathlib import PurePosixPath

import pytest
from window_builders import START, book, chapter, clip, engine, job

from recitara.contract.jobs import JobKind, JobState, Question, Step
from recitara.contract.projects import CheckCounts, ProjectSummary
from recitara.contract.services import ProviderEntry
from recitara.contract.wording.format import chapter_name, clock, count, join, length, size
from recitara.desktop.model.chapter_pattern import preview_pattern
from recitara.desktop.model.cover import binding_for, split_title, title_size
from recitara.desktop.model.engines import (
    automatic_engine,
    badges_of,
    engines_of,
    install_label,
    key_page,
    needs_of,
    obstacle,
)
from recitara.desktop.model.files import select
from recitara.desktop.model.job_progress import (
    announcement,
    describe_job,
    progress_line,
    time_left,
    tray_line,
)
from recitara.desktop.model.next_step import Section, next_step, section_status
from recitara.desktop.model.providers import model_names, readers, without_key
from recitara.desktop.model.report import describe_problem, lines_to_hear
from recitara.desktop.model.settings import describe_keys
from recitara.domain.engine import EngineTier
from recitara.domain.report import ChapterReport, Rewrite, WordIssue, WordIssueKind

TEXT = "Title\n\nLetter 1\nTo Mrs. Saville\n\nLetter 2 was lost.\nLetter 3\n\n  LETTER 4  \n"


def test_a_pattern_finds_headings_on_any_line_or_where_a_block_of_text_begins():
    found = preview_pattern(TEXT, r"^Letter \d+$").matches
    assert [(heading.line, heading.text) for heading in found] == [(3, "Letter 1"), (7, "Letter 3")]
    (found,) = preview_pattern(TEXT, r"^Letter \d+$", in_blocks=True).matches
    assert (found.line, found.text) == (3, "Letter 1")


def test_a_pattern_may_have_flags_and_group_names():
    preview = preview_pattern(TEXT, r"(?i)^letter (?P<number>\d+)$")
    assert preview.error == ""
    assert [m.line for m in preview.matches] == [3, 7, 9]


def test_a_pattern_that_is_not_finished_is_explained():
    assert "not complete" in preview_pattern(TEXT, "^(Letter").error


def test_a_pattern_that_would_take_for_ever_is_explained():
    preview = preview_pattern("THE PROJECT GUTENBERG EBOOK OF EMMA, FOR ANYONE.", "^([A-Z]+ ?)+$")
    assert "Write [A-Z ]+ instead" in preview.error


def test_no_pattern_finds_nothing_and_is_no_mistake():
    assert preview_pattern(TEXT, "  ") == preview_pattern("", "")


def paths(*names):
    return [PurePosixPath(name) for name in names]


def test_chosen_files_are_sorted_by_number_not_by_letter():
    chosen = select(paths("b/Chapter 10.txt", "b/Chapter 2.txt"))
    assert [str(f) for f in chosen.files] == ["b/Chapter 2.txt", "b/Chapter 10.txt"]


def test_what_is_not_a_book_is_set_aside_and_named():
    chosen = select(paths("book.EPUB", "cover.jpg", ".git/a.txt"))
    assert [str(f) for f in chosen.files] == ["book.EPUB"]
    assert [str(f) for f in chosen.ignored] == ["cover.jpg", ".git/a.txt"]


def test_only_what_is_hidden_inside_a_chosen_folder_is_set_aside():
    below = PurePosixPath("/data/.books/emma")
    chosen = select([below / "1.txt", below / ".trash/2.txt"], below)
    assert chosen.files == (below / "1.txt",)


@pytest.mark.parametrize(
    ("seconds", "words"),
    [
        (None, ""),
        (20, "less than a minute left"),
        (300, "about 5 min left"),
        (5400, "about 1.5 h left"),
        (7200, "about 2 h left"),
        (50000, "about 14 h left"),
    ],
)
def test_the_time_left_is_told_in_words(seconds, words):
    assert time_left(seconds) == words


def test_a_failed_job_gives_its_reason():
    failed = job(state=JobState.FAILED, error="The disk is full.")
    assert describe_job(failed) == "The disk is full."
    assert announcement(failed, "Emma") == ("Recording “Emma” stopped", "The disk is full.")


def test_progress_says_only_what_is_known():
    now = START + timedelta(seconds=100)
    assert progress_line(job(done=25), now) == "25 %, about 5 min left"
    assert progress_line(job(done=1), now) == "1 %"
    assert progress_line(job(total=0), now) == ""


def test_the_tray_says_which_book_how_far_and_how_long():
    now = START + timedelta(seconds=870)
    assert tray_line(job(done=42), "Emma", now) == ("Recording “Emma”, 42 %, about 20 minutes left")


def test_a_question_is_announced_as_one():
    asked = job(kind=JobKind.ANALYSE, question=Question(number=1, text="Who?", answer_file="a"))
    assert describe_job(asked) == "Waiting for your answer"
    assert announcement(asked, "Emma")[0] == "“Emma” has a question for you"
    refused = asked.question.model_copy(update={"refusals": 1, "refused": "It is not complete."})
    asked = asked.model_copy(update={"question": refused})
    assert announcement(asked, "Emma") == (
        "Your answer about “Emma” cannot be used",
        "It is not complete.",
    )


def test_a_job_of_several_parts_says_what_it_is_doing_now():
    step = Step(kind=JobKind.EXPORT, number=3, of=3, started_at=START)
    assert describe_job(job(kind=JobKind.MAKE, step=step)) == "Writing the files"
    assert describe_job(job(stage="download")) == "Downloading what is missing"


@pytest.mark.parametrize(
    ("project", "section", "action"),
    [
        (book(), "text", "Check the text"),
        (book(analysed=True, lines_to_check=12), "script", "Check the script"),
        (book(analysed=True), "cast", "Meet the cast"),
        (book(analysed=True, pending=(2,)), "make", "Record the rest"),
        (book(pending=(1, 2)), "make", "Record the rest"),
        (ProjectSummary(id="b", title="B", chapters=3), "text", "Check the text"),
        (book(analysed=True, pending=()), "listen", "Listen"),
    ],
)
def test_the_next_step_follows_from_what_is_done(project, section, action):
    step = next_step(project)
    assert (step.section, step.action) == (section, action)


def test_chapters_that_are_left_out_do_not_count():
    some = next_step(book(analysed=True, left_out=1, pending=(1,)))
    assert (some.status, some.action) == ("1 of 2 chapters recorded", "Record the rest")
    none = next_step(book(analysed=True, left_out=2, pending=(2,)))
    assert none.section == "cast"
    assert next_step(book(left_out=2, pending=(0,))).status == "1 chapter, not read yet"


def test_the_spine_says_what_waits_in_every_part():
    chapters = [
        chapter(
            0, has_audio=True, duration_s=600, checks=CheckCounts(warnings=2), lines_to_check=1
        ),
        chapter(1, has_audio=True, duration_s=540),
        chapter(2, excluded=True, lines_to_check=9),
    ]
    said = {s: section_status(s, chapters, 12) for s in Section}
    assert said == {
        "text": "2 chapters",
        "cast": "12 voices",
        "script": "1 line to check",
        "make": "2 of 2 recorded",
        "listen": "2 lines to hear",
    }
    fine = [chapter(0, has_audio=True, duration_s=600)]
    assert section_status(Section.LISTEN, fine, 1) == "10 min"
    assert section_status(Section.CAST, fine, None) == "after the first reading"
    unread = chapter(1, has_script=False)
    assert section_status(Section.SCRIPT, [unread], None) == "after the first reading"
    assert section_status(Section.SCRIPT, [*fine, unread], 1) == "1 of 2 read"


def test_engines_that_are_ready_come_first_in_their_family():
    listed = [
        engine("chatterbox", available=False),
        engine("pico"),
        engine("piper", automatic=True),
        engine("kokoro", available=False, automatic=True),
    ]
    family = [e.info.id for e in engines_of(listed, EngineTier.LOCAL)]
    assert family == ["pico", "piper", "chatterbox", "kokoro"]


def test_choose_for_me_never_means_an_engine_the_service_would_not_take():
    paid = engine("elevenlabs", tier=EngineTier.REMOTE)
    english = engine("piper", automatic=True)
    assert automatic_engine([paid]) is None
    assert automatic_engine([paid, english]) is english
    assert automatic_engine([paid, english], "de") is None
    # Audio made with these must not be given away, which nobody expects.
    own = engine("system", tier=EngineTier.CLASSIC, automatic=True, private_use=True)
    assert automatic_engine([own, english]) is english
    assert automatic_engine([own]) is own
    assert "For private listening" in badges_of(own.info)


def test_an_engine_says_what_it_needs_and_what_is_in_the_way():
    big = engine("qwen3", available=False, needs_gpu=True, download_mb=7400, can_install=True)
    assert needs_of(big.info) == "7.4 GB on the disk and a graphics card to be quick enough"
    assert badges_of(big.info) == ["Needs a graphics card"]
    assert install_label(big.info) == "Install Qwen3, 7.4 GB"
    assert obstacle(big) == "It is not there."
    program = engine("flite", tier=EngineTier.CLASSIC, available=False, fix="Run: get flite")
    assert obstacle(program) == "It is not there. Run: get flite"
    assert obstacle(engine("piper"), "de") == "It cannot read the language of this book."
    assert obstacle(engine("piper"), "en-GB") == ""


def test_the_way_to_a_key_is_taken_from_what_the_service_says():
    fix = "Get a key at https://example.org/keys, and enter it in the settings."
    paid = engine("openai", tier=EngineTier.REMOTE, available=False, fix=fix)
    assert key_page(paid) == "https://example.org/keys"
    assert key_page(engine("piper", available=False, fix=fix)) == ""


def provider(name, *, configured=True, **changes):
    values = {"id": name.lower(), "name": name, "models": ("good",), "default_model": "good"}
    values |= {"configured": configured, "needs_key": not configured, "base_url": ""}
    return ProviderEntry(**{**values, **changes})


def test_only_those_who_can_read_now_are_offered_and_the_rest_is_mentioned():
    known = [
        provider("Cloud", configured=False),
        provider("Home"),
        provider("Sky", configured=False),
    ]
    assert [r.id for r in readers(known, "none")] == ["home", "none"]
    assert [r.id for r in readers(known, "cloud")] == ["cloud", "home", "none"]
    assert without_key(known) == "Cloud and Sky can be used after you add a key."
    assert model_names(known[1], ["small", "good"]) == ["good", "small"]


def test_a_key_says_what_it_is_for():
    engines = [engine("openai", tier=EngineTier.REMOTE), engine("azure", tier=EngineTier.REMOTE)]
    keys = {"openai": "set", "azure.region": "", "new_thing": ""}
    described = describe_keys(keys, engines, [provider("OpenAI")])
    assert [(k.name, k.saved, k.use) for k in described] == [
        ("Openai", True, "For the first reading and voices."),
        ("Azure, region", False, "For voices."),
        ("New_thing", False, ""),
    ]


def issue(kind, expected="", heard="", at=0):
    return WordIssue(kind=kind, expected=expected, heard=heard, word_index=at)


def test_a_problem_in_a_recording_is_told_in_words():
    kinds = WordIssueKind
    found = clip(
        issue(kinds.MISSING, "I"),
        issue(kinds.MISSING, "that", at=4),
        issue(kinds.DIFFERENT, "Eleanore", "Eleanor", at=6),
        problems=("Too quiet",),
    )
    assert describe_problem(found) == (
        "Too quiet. We could not hear “I” and “that”. “Eleanore” sounded like “Eleanor”."
    )
    assert describe_problem(clip()) != ""


def test_replaced_words_need_an_ear_until_somebody_has_listened():
    changed = clip(rewrites=(Rewrite(written="gaol", spoken="jail"),))
    fine = changed.model_copy(update={"accepted": True})
    report = ChapterReport(chapter=0, clips=(clip(), changed, fine))
    assert lines_to_hear(report) == [changed]


def test_words_and_numbers_agree_with_each_other():
    assert count(1, "line") == "1 line"
    assert count(1200, "line") == "1,200 lines"
    assert join(["a", "b", "c"]) == "a, b and c"
    assert size(40_000_000) == "40 MB"


def test_lengths_never_show_sixty_minutes():
    assert length(59.4) == "59 sec"
    assert length(3599) == "1 h 00 min"
    assert clock(3723) == "1:02:03"


@pytest.mark.parametrize(
    ("title", "index", "name"),
    [
        ("IV", 3, "Chapter IV"),
        ("12.", 11, "Chapter 12"),
        ("A Case of Identity", 2, "A Case of Identity"),
        ("", 4, "Chapter 5"),
    ],
)
def test_only_a_bare_number_gets_the_word_chapter(title, index, name):
    assert chapter_name(title, index) == name


def test_a_title_always_gets_the_same_binding():
    assert binding_for("Emma") == binding_for("emma")
    known = binding_for("The Canterville Ghost")
    assert (known.cloth.name, known.mark.mark) == ("aubergine", ":")
    assert binding_for("🐋 Moby-Dick").cloth.name


def test_a_subtitle_moves_out_of_the_way_of_the_title():
    assert split_title("Frankenstein; Or, The Modern Prometheus") == (
        "Frankenstein",
        "Or, The Modern Prometheus",
    )
    assert split_title("Emma") == ("Emma", "")
    assert title_size("Middlemarch") < title_size("Emma")
    assert title_size("") > 0
