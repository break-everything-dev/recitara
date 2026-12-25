"""Settings are shown and changed by their names, in words people use."""

import pytest

from recitara.contract.consequences import to_do_again
from recitara.contract.errors import InvalidChangeError
from recitara.contract.projects import Stages, StageState
from recitara.contract.services import Preferences
from recitara.contract.settings import (
    SettingKind,
    as_change,
    in_words,
    list_settings,
    names_meant,
    setting_names,
    understand,
    understand_all,
    value_of,
)
from recitara.domain.settings import PauseSettings, ProductionSettings


def test_a_setting_comes_with_all_that_is_needed_to_choose_it() -> None:
    quiet = ProductionSettings(pauses=PauseSettings(sentence=1))
    listed = {s.name: s for s in list_settings(quiet, ProductionSettings())}
    sentence = listed["pauses.sentence"]
    assert (sentence.value, sentence.default, sentence.changed) == (1, 0.6, True)
    assert (sentence.least, sentence.most, sentence.unit) == (0, 5, "seconds")
    assert not listed["pauses.paragraph"].changed
    assert listed["validation.enabled"].kind is SettingKind.SWITCH
    assert listed["cast_mode"].choices == ("full_cast", "single_reader")
    assert listed["output.formats"].kind is SettingKind.CHOICES
    assert listed["output.bit_depth"].choices == ("16", "24")
    assert listed["engine"].kind is SettingKind.TEXT


@pytest.mark.parametrize(
    ("name", "said", "meant"),
    [
        ("pauses.sentence", "0.8", 0.8),
        ("output.loudness_lufs", "-16", -16.0),
        ("soundscape.bed_level", "10%", 0.1),
        ("soundscape.bed_level", "0.1", 0.1),
        ("validation.enabled", "off", False),
        ("validation.enabled", "Yes", True),
        ("cast_mode", "single-reader", "single_reader"),
        ("output.formats", "MP3, m4b,mp3", ["mp3", "m4b"]),
        ("output.bit_depth", "24", 24),
        ("engine", " kokoro ", "kokoro"),
    ],
)
def test_what_people_type_is_understood(name: str, said: str, meant: object) -> None:
    assert understand(ProductionSettings, name, said) == meant


@pytest.mark.parametrize(
    ("name", "said", "takes"),
    [
        ("pauses.sentence", "9", "a number from 0 to 5 seconds"),
        ("pauses.sentence", "10%", "a number from 0 to 5 seconds"),
        ("variation", "nan", "a number from 0 to 1.5"),
        ("validation.max_retries", "1.5", "a whole number from 0 to 10 times"),
        ("validation.enabled", "perhaps", "on or off"),
        ("soundscape.cue_level", "120%", "0 to 1, or 0% to 100%"),
        ("cast_mode", "", "full_cast or single_reader"),
        ("output.formats", ",", "one or more of mp3, m4b, m4a, opus, flac, wav"),
        ("output.bit_depth", "20", "16 or 24 bit"),
    ],
)
def test_what_does_not_fit_is_answered_with_what_would(name: str, said: str, takes: str) -> None:
    with pytest.raises(InvalidChangeError) as caught:
        understand(ProductionSettings, name, said)
    assert f"“{said}” does not fit {name}. It takes {takes}" in str(caught.value)


def test_every_value_can_be_typed_as_it_is_shown() -> None:
    for model in (ProductionSettings, Preferences):
        for name in setting_names(model):
            value = value_of(model(), name)
            assert understand(model, name, in_words(value)) == value, name


def test_a_mistyped_name_is_answered_with_a_better_one() -> None:
    for wrong, right in (("paragraph", "pauses.paragraph"), ("langage", "language")):
        with pytest.raises(InvalidChangeError, match=f"Did you mean {right}"):
            understand(ProductionSettings, wrong, "1")
    with pytest.raises(InvalidChangeError, match="There are: cast_mode, "):
        understand(ProductionSettings, "volume", "1")
    assert names_meant(ProductionSettings, "soundscape")[0] == "soundscape.enabled"


def test_several_changes_become_one_patch() -> None:
    chosen = understand_all(
        ProductionSettings, ["pauses.sentence=1", "pauses.paragraph=2", "language=de"]
    )
    assert as_change(chosen) == {"pauses": {"sentence": 1.0, "paragraph": 2.0}, "language": "de"}
    with pytest.raises(InvalidChangeError, match="not of the form NAME=VALUE"):
        understand_all(ProductionSettings, ["language"])


# --- What a change leads to -----------------------------------------------------------------


def after(pending: tuple[int, ...] = (), remix: tuple[int, ...] = ()) -> Stages:
    changed = bool(pending)
    return Stages(
        cast=StageState(done=True),
        rendered=StageState(done=True, stale=changed, pending=pending, remix_only=remix),
        exported=StageState(done=True, stale=changed),
    )


@pytest.mark.parametrize(
    ("name", "stages", "told"),
    [
        ("variation", after((0, 1)), "2 chapters have to be recorded again. The finished files"),
        ("validation.enabled", after((0,)), "1 chapter has to be gone through again; the record"),
        ("pauses.sentence", after((0, 1), (0, 1)), "2 chapters have to be put together again,"),
        ("output.formats", after(), ""),
    ],
)
def test_people_are_told_what_no_longer_fits(name: str, stages: Stages, told: str) -> None:
    assert to_do_again([name], after(), stages).startswith(told)


def test_what_was_to_be_done_before_is_no_news() -> None:
    before = after((0, 1), (1,))
    assert to_do_again(["seed"], before, before) == ""
    assert to_do_again(["seed"], before, after((0, 1))) == "1 chapter has to be recorded again."
