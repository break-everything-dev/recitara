"""What goes over the internet: said beforehand, begun by a click, and done without if wished."""

import time

import pytest
from sampled import SampledWindow, wait_until

from recitara.client import Client
from recitara.contract.downloads import CATALOGUE, LISTENING, SOUNDS
from recitara.ports import RecitaraError

GHOST = "the-canterville-ghost"
CLOUD = "sample-key-for-tests"


def new_computer(open_window, **options) -> SampledWindow:
    """A window of somebody for whom nothing has been fetched yet."""
    return open_window(state="new", **options)


def fetched(window: SampledWindow) -> set[str]:
    return {item.id for item in window.served.client.downloads() if item.here}


def offline(window: SampledWindow) -> bool:
    return window.served.client.config().offline


# ---- the page of the settings ----


def test_the_page_lists_what_can_be_fetched_and_everybody_who_can_be_contacted(open_window) -> None:
    window = new_computer(open_window)
    window.show("settings", part="internet")
    said = window.words()
    assert "148 MB from huggingface.co." in said
    assert "www.gutenberg.org" in said
    assert "api.openai.com" in said
    assert "Gets the text of the book" in said
    assert fetched(window) == set()


def test_something_is_fetched_with_progress_and_is_here_afterwards(open_window) -> None:
    window = new_computer(open_window, pace_s=0.05)
    window.show("settings", part="internet")
    row = window.item("DownloadRow", item=LISTENING)
    window.click(window.item("Button", inside=row, text="Download"))
    wait_until(lambda: window.items("JobStatus", inside=row), "the progress")
    wait_until(lambda: row.property("here"), "the model")
    window.settle()
    assert "Here" in {words.property("text") for words in window.items("Words", inside=row)}
    assert LISTENING in fetched(window)
    assert SOUNDS not in fetched(window)


def test_a_switch_keeps_recitara_offline_and_closes_the_downloads(open_window) -> None:
    window = new_computer(open_window)
    window.show("settings", part="internet")
    switch = window.item("Switch", label="Stay offline")
    window.click(window.item("QQuickSwitch", inside=switch))
    wait_until(lambda: offline(window), "the choice")
    window.settle()
    buttons = window.items("Button", text="Download")
    assert buttons
    assert not any(button.property("enabled") for button in buttons)
    window.click(window.item("QQuickSwitch", inside=switch))
    wait_until(lambda: not offline(window), "the way back")


def test_a_wish_of_the_environment_is_shown_and_cannot_be_switched(
    open_window, monkeypatch
) -> None:
    monkeypatch.setenv("RECITARA_OFFLINE", "1")
    window = open_window()
    window.show("settings", part="internet")
    switch = window.item("Switch", label="Stay offline")
    assert switch.property("on")
    assert not switch.property("enabled")
    assert "The environment variable RECITARA_OFFLINE decides this." in window.words()


# ---- making a book ----


def test_what_the_button_fetches_stands_above_it(open_window) -> None:
    window = new_computer(open_window)
    window.show("make", GHOST)
    said = window.words()
    assert "Downloaded first, because it is not on this computer yet:" in said
    assert "The voices of Kokoro, 354 MB from huggingface.co and github.com" in said
    assert "The listening model, 148 MB from huggingface.co" in said
    assert "up to 12 MB from huggingface.co and upload.wikimedia.org" in said
    assert fetched(window) == set()


def test_recording_it_all_again_says_what_it_fetches(open_window) -> None:
    window = new_computer(open_window)
    window.show("make", GHOST)
    window.click(window.item("Button", text="Record it all again…"))
    wait_until(lambda: "Downloads first: the voices of Kokoro (354 MB" in window.words())
    window.click(window.item("Button", text="Keep the recording"))
    window.click(window.item("Button", text="Choose chapters…"))
    some = window.recitara.bridge.book.make.partly.some
    some.settle("1")
    window.settle()
    assert "Downloads first" not in some.summary
    window.click(window.item("Switch", label="Record again what is finished"))
    wait_until(lambda: "Downloads first: the voices of Kokoro" in some.summary, "the downloads")


def test_with_everything_here_nothing_is_said(window) -> None:
    window.show("make", GHOST)
    assert "Download" not in window.words()


def test_the_announcement_follows_the_switch_however_slow_it_is(open_window, monkeypatch) -> None:
    window = new_computer(open_window)
    window.show("make", GHOST)
    assert "Downloaded first" in window.words()
    change = Client.update_config

    def slowly(client: Client, *args, **options):
        time.sleep(0.2)
        return change(client, *args, **options)

    monkeypatch.setattr(Client, "update_config", slowly)
    window.recitara.bridge.settings.internet.setOffline(True)
    wait_until(lambda: "The lines will not be compared with the page" in window.words(), "the news")
    assert "Downloaded first" not in window.words()


def test_a_small_window_says_it_as_well(open_window) -> None:
    window = new_computer(open_window)
    window.window.resize(960, 640)
    window.show("make", GHOST)
    assert "Downloads first: " in window.words()
    assert "the listening model (148 MB from huggingface.co)" in window.words()


def test_trying_a_sound_says_what_it_may_fetch(open_window) -> None:
    window = new_computer(open_window)
    window.show("script", GHOST, "0")
    page = window.recitara.bridge.book.script
    wait_until(lambda: page.set, "the chapter")
    page.openNote("cue", window.served.client.script(GHOST, 0).value.cues[0].id)
    wait_until(lambda: "Recitara may download the recording, at most 3 MB" in window.words())
    window.hub.services.configure({"allow_sound_download": False}, refused=pytest.fail)
    wait_until(lambda: "Recitara may download" not in window.words(), "the news of the switch")


# ---- Project Gutenberg ----


def test_nothing_is_fetched_or_asked_while_somebody_types(open_window, monkeypatch) -> None:
    asked: list[str] = []
    search = Client.search_gutenberg
    monkeypatch.setattr(
        Client, "search_gutenberg", lambda c, text: asked.append(text) or search(c, text)
    )
    window = new_computer(open_window)
    window.show("new")
    assert "Your first search downloads it, 6 MB from www.gutenberg.org" in window.words()
    window.click(window.item("SearchField", label="Title or author"))
    window.type("austen")
    window.settle(1.0)
    assert (asked, fetched(window)) == ([], set())
    window.click(window.item("Button", text="Download and search"))
    wait_until(lambda: "Emma" in window.words(), "the books")
    assert (asked, fetched(window)) == (["austen"], {CATALOGUE})
    wait_until(lambda: "The catalogue is on this computer." in window.words(), "the news of it")
    assert window.item("Button", text="Search")


# ---- language models ----


def test_only_a_button_asks_a_company_which_models_it_has(open_window, monkeypatch) -> None:
    asked: list[str] = []

    def models(_: Client, provider: str) -> list[str]:
        asked.append(provider)
        return ["brand-new"]

    monkeypatch.setattr(Client, "models", models)
    monkeypatch.setenv("OPENAI_API_KEY", CLOUD)
    window = open_window()
    window.served.client.update_config({"llm_provider": "openai"}, {"openai": CLOUD})
    window.show("settings", part="reading")
    picker = window.item("ModelPicker")
    wait_until(
        lambda: "The text of the book is sent to api.openai.com" in window.words(), "the warning"
    )
    window.show("text", "the-yellow-wallpaper")
    window.show("make", "the-yellow-wallpaper")
    window.show("settings", part="reading")
    assert asked == []
    picker = window.item("ModelPicker")
    window.click(
        window.item("Button", inside=picker, text="Ask api.openai.com which models it has")
    )
    wait_until(lambda: asked == ["openai"], "the question")
    field = window.item("SuggestField", inside=picker)
    wait_until(lambda: "brand-new" in field.property("suggestions"), "the answer")


def test_a_company_that_does_not_answer_can_be_asked_again(open_window, monkeypatch) -> None:
    def refuse(_: Client, provider: str) -> list[str]:
        raise RecitaraError("There is no connection.")

    monkeypatch.setattr(Client, "models", refuse)
    window = open_window()
    window.served.client.update_config({"llm_provider": "openai"}, {"openai": CLOUD})
    window.show("settings", part="reading")
    ask = "Ask api.openai.com which models it has"
    window.click(window.item("Button", text=ask))
    wait_until(lambda: "There is no connection." in window.words(), "the reason")
    assert window.item("Button", text=ask)
    monkeypatch.setattr(Client, "models", lambda *_: ["brand-new"])
    window.click(window.item("Button", text=ask))
    wait_until(lambda: not window.items("Button", text=ask), "the answer")
