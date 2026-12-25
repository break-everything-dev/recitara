"""The settings behind "More settings", and choosing some chapters."""

import pytest
from window_builders import chapter, engine

from recitara.contract.settings import list_settings, setting_names
from recitara.desktop.model import book_settings as says
from recitara.desktop.model import chapter_choice as choice
from recitara.desktop.model.making import Need, Plan
from recitara.domain.engine import EngineTier
from recitara.domain.settings import (
    OutputSettings,
    PauseSettings,
    ProductionSettings,
    ValidationSettings,
)

READING, PAUSES, CHECKING, FILES = says.GROUPS


def described(settings: ProductionSettings):
    return says.by_name(list_settings(settings, ProductionSettings()))


def test_every_setting_can_be_reached_and_none_twice() -> None:
    grouped = [words.name for group in says.GROUPS for words in group.settings]
    assert len(grouped) == len(set(grouped))
    assert set(grouped).isdisjoint(says.BIG_CHOICES)
    assert set(grouped) | says.BIG_CHOICES == set(setting_names(ProductionSettings))


def test_a_changed_setting_leads_back_to_the_usual_value() -> None:
    settings = described(ProductionSettings(pauses=PauseSettings(sentence=0.85)))
    rows = {row["name"]: row for row in says.rows_of(PAUSES, settings)}
    changed, usual = rows["pauses.sentence"], rows["pauses.paragraph"]
    assert (changed["words"], changed["back"]) == ("0.85 s", "Back to 0.6 s")
    assert "Commas and “she said” get a part of it." in changed["about"]
    assert (usual["words"], usual["back"]) == ("1.15 s", "")
    assert (changed["least"], changed["most"]) == (0, 5)


@pytest.mark.parametrize(
    ("name", "value", "words"),
    [
        ("output.loudness_lufs", -19.0, "−19 LUFS"),
        ("validation.min_match", 0.9, "90 %"),
        ("validation.max_retries", 0, "never"),
        ("validation.max_retries", 2, "twice"),
        ("validation.max_retries", 5.0, "5 times"),
        ("variation", 1.0, "1"),
        ("output.one_file_per_chapter", False, "off"),
    ],
)
def test_values_are_said_with_their_units(name: str, value: object, words: str) -> None:
    assert says.in_words(described(ProductionSettings())[name], value) == words


def test_a_group_says_how_it_stands_before_it_is_opened() -> None:
    usual = described(ProductionSettings())
    assert [says.note_on(group, usual) for group in says.GROUPS] == [
        "English",
        "as usual",
        "on",
        "as usual",
    ]
    changed = described(
        ProductionSettings(
            language="de",
            seed=8,
            validation=ValidationSettings(enabled=False, max_retries=1),
            output=OutputSettings(loudness_lufs=-16, one_file_per_chapter=False),
        )
    )
    assert [says.note_on(group, changed) for group in says.GROUPS] == [
        "German, 1 changed",
        "as usual",
        "off, 1 changed",
        "2 changed",
    ]


def test_without_checking_there_is_nothing_to_say_about_how() -> None:
    off = described(ProductionSettings(validation=ValidationSettings(enabled=False)))
    assert [row["name"] for row in says.rows_of(CHECKING, off)] == ["validation.enabled"]


def test_the_language_of_a_file_is_in_the_list_as_it_is_written() -> None:
    names = {option["text"]: option["value"] for option in says.languages("en-GB")}
    assert (names["English (en-GB)"], names["English"]) == ("en-GB", "en")
    assert {o["text"]: o["value"] for o in says.languages("no")}["Norwegian"] == "no"
    assert {o["text"]: o["value"] for o in says.languages("tlh")}["tlh"] == "tlh"
    texts = [option["text"] for option in says.languages("de")]
    assert texts == sorted(set(texts))


# ---- some chapters ----


def done(index: int, **changes):
    return chapter(index, has_audio=True, duration_s=600, **changes)


BOOK = [done(0), done(1, stale=True), chapter(2, words=1550), chapter(3, has_script=False)]


def plan(*chapters) -> Plan:
    return Plan(Need.RECORDING, chapters, tuple(c for c in chapters if not c.has_audio))


def test_the_choice_begins_with_what_comes_next() -> None:
    assert choice.first_choice(BOOK, reading=False) == {1}
    assert choice.first_choice(BOOK, reading=True) == {3}
    assert choice.first_choice([done(0)], reading=False) == set()


def test_each_chapter_says_how_far_it_is() -> None:
    assert [choice.note_on(c, reading=False) for c in BOOK] == [
        "10 min, recorded",
        "about 6 min, changed since",
        "about 10 min, not recorded yet",
        "about 6 min, not read yet",
    ]
    assert choice.note_on(BOOK[0], reading=True) == "about 6 min, has been read"


def test_the_button_says_what_it_will_do() -> None:
    def said(*chosen: int, reading: bool = False, again: bool = False) -> tuple[str, str]:
        those = choice.those(BOOK, chosen)
        return (
            choice.button(those, reading=reading, again=again),
            choice.summary(those, reading=reading, again=again).partition(".")[0],
        )

    assert said(0) == ("Write the files", "1 chapter is recorded already")
    assert said(0, again=True) == (
        "Record this chapter again",
        "1 chapter is recorded, about 6 min of audio, and written as files",
    )
    assert said(2, 3) == (
        "Make these 2 chapters",
        "2 chapters are read and recorded, about 16 min of audio, and written as files",
    )
    assert said(3, reading=True) == (
        "Read this chapter",
        "1 chapter is read, to find out who speaks and how",
    )
    assert said()[1] == "Tick some below, or write them like this: 1-3, 7"


def test_the_first_chapter_is_offered_until_something_is_recorded() -> None:
    assert choice.trial(plan(chapter(1), chapter(2))) == 1
    assert choice.trial(plan(chapter(0))) is None
    assert choice.trial(plan(done(0), chapter(1))) is None


def test_starting_over_says_what_it_costs() -> None:
    book = plan(done(0), chapter(1))
    assert choice.can_start_over(book)
    assert not choice.can_start_over(plan(chapter(0), chapter(1)))
    assert not choice.can_start_over(plan(done(0), chapter(1, has_script=False)))
    assert "2 chapters, about 13 min of audio" in choice.before_starting_over(book, None)
    paid = engine("gemini", tier=EngineTier.REMOTE).info
    assert "costs money again" in choice.before_starting_over(book, paid)
    assert "money" not in choice.before_starting_over(book, engine("kokoro").info)
