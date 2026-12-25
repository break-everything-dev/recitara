"""The settings most people never need, on the page where the recording is made."""

import pytest
from PySide6.QtCore import Qt
from sampled import SampledWindow, wait_until

GHOST = "the-canterville-ghost"


@pytest.fixture
def make(window: SampledWindow) -> SampledWindow:
    """The Make page of a book of which two chapters are recorded."""
    window.show("make", GHOST)
    return window


def settings(sample: SampledWindow):
    return sample.served.client.project(GHOST).settings


def field(sample: SampledWindow, name: str):
    return sample.item("SettingField", name=name)


def write(sample: SampledWindow, name: str, text: str) -> None:
    """Replace what is in the field of a setting. Below it is a long line of help."""
    sample.click(sample.item("QQuickTextField", inside=field(sample, name)))
    sample.press(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    sample.press(Qt.Key.Key_Delete)
    sample.type(text)
    sample.press(Qt.Key.Key_Return)


def test_a_longer_pause_says_what_it_leads_to_and_can_be_taken_back(make) -> None:
    make.click(make.item("Words", text="Pauses"))
    slider = make.item("Slider", inside=field(make, "pauses.sentence"))
    assert slider.property("words") == "0.6 s"
    assert "Commas and “she said” get a part of it." in slider.property("hint")
    handle = next(i for i in make.items(inside=slider) if i.activeFocusOnTab())
    handle.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    make.press(Qt.Key.Key_Right)
    assert settings(make).pauses.sentence == pytest.approx(0.65)
    assert "2 chapters have to be put together again" in make.words()
    assert "1 changed" in make.words()
    make.click(make.item("Link", text="Take it back"))
    assert settings(make).pauses.sentence == pytest.approx(0.6)


def test_a_setting_goes_back_to_the_usual_value(make) -> None:
    make.recitara.bridge.book.make.more.choose("variation", 0.5)
    make.click(make.item("Words", text="Language and variation"))
    make.click(make.item("Link", text="Back to 1"))
    make.settle()
    assert settings(make).variation == 1
    assert not make.items("Link", text="Back to 1")


def test_checking_is_easy_to_find_and_to_switch_off(make) -> None:
    make.click(make.item("Words", text="Checking"))
    assert "How strict the check is" in make.words()
    make.click(make.item("Words", text="Compare the recording with the text"))
    make.settle()
    assert not settings(make).validation.enabled
    assert "How strict the check is" not in make.words()
    assert "2 chapters have to be gone through again; the recordings are kept." in make.words()


def test_a_number_that_does_not_fit_says_what_would(make) -> None:
    make.click(make.item("Words", text="Language and variation"))
    write(make, "seed", "many")
    assert "“many” does not fit. It takes a whole number from 0" in make.words()
    assert settings(make).seed == 7
    make.click(make.item("Button", text="Take another number"))
    make.settle()
    assert settings(make).seed != 7
    assert "does not fit" not in make.words()


def test_any_listening_model_can_be_named(make) -> None:
    make.click(make.item("Words", text="Checking"))
    typed = make.item("SuggestField", inside=field(make, "validation.recogniser"))
    assert typed.property("text") == ""
    write(make, "validation.recogniser", "distil-large-v3")
    assert settings(make).validation.recogniser == "distil-large-v3"
    write(make, "validation.recogniser", "")
    assert settings(make).validation.recogniser == "auto"


def test_another_language_says_which_voices_cannot_read_it(make) -> None:
    page = make.recitara.bridge.book.make
    page.engine.choose("kokoro")
    make.settle()
    make.click(make.item("Words", text="Language and variation"))
    page.more.choose("language", "cy")
    wait_until(lambda: page.obstacle, "the obstacle")
    assert page.obstacle in make.words()
    assert "It cannot read the language of this book." in make.words()
    assert make.served.client.project(GHOST).metadata.language == "cy"


def test_everything_is_there_while_the_book_is_being_recorded_too(open_window) -> None:
    sample = open_window("recording")
    sample.show("make", GHOST)
    sample.click(sample.item("Words", text="Choices for this recording"))
    sample.click(sample.item("Words", text="Checking"))
    assert "Compare the recording with the text" in sample.words()
