"""The settings, against the real service, in the hands of a person."""

import pytest
from PySide6.QtCore import Qt
from sampled import SampledWindow, wait_until

from recitara.contract.services import ConfigView
from recitara.licences import components

SECRET = "sample-key-for-tests"


def settings(window: SampledWindow, group: str) -> SampledWindow:
    window.show("settings", part=group)
    return window


def row(window: SampledWindow, engine: str):
    return window.item("EngineRow", engine=engine)


def config(window: SampledWindow) -> ConfigView:
    return window.served.client.config()


def test_the_groups_are_a_list_for_the_keyboard_and_back_leaves_them(window) -> None:
    settings(window, "")
    assert "Size of the text" in window.words()
    tab = window.item("SettingsTab", label="Appearance")
    tab.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    window.press(Qt.Key.Key_Down)
    assert "When I close the window" in window.words()
    window.press(Qt.Key.Key_Down)
    assert "Where the voices come from" in window.words()
    window.hub.navigation.back()
    assert window.hub.navigation.place.page == "library"


def test_an_engine_is_installed_with_progress_and_can_then_be_chosen(open_window) -> None:
    window = settings(open_window(pace_s=0.05), "voices")
    assert not row(window, "pocket").property("usable")
    window.click(window.item("Button", text="Install Pocket TTS, 1.2 GB"))
    wait_until(lambda: "of about 100 MB" in window.words(), "news of the download")
    assert "Installing" in window.words()
    wait_until(lambda: row(window, "pocket").property("usable"), "the engine")
    window.settle()
    window.click(window.item("Radio", text="Pocket TTS"))
    wait_until(lambda: config(window).engine == "pocket", "the choice")
    assert row(window, "pocket").property("chosen")


def test_an_installation_can_be_stopped(open_window) -> None:
    window = settings(open_window(pace_s=0.2), "voices")
    window.click(window.item("Button", text="Install Pocket TTS, 1.2 GB"))
    window.click(wait_until(lambda: window.items("Button", text="Stop"), "a way out")[0])
    wait_until(lambda: not window.hub.jobs.active, "the end")
    window.settle()
    assert window.item("Button", text="Install Pocket TTS, 1.2 GB")


def test_an_installation_that_fails_says_why_and_can_be_tried_again(window) -> None:
    settings(window, "voices")
    window.click(window.item("Button", text="Install Qwen3-TTS, 7.4 GB"))
    wait_until(lambda: "The disk is full" in window.words(), "the reason")
    window.settle()
    assert window.item("Button", text="Try to install it again")


def test_an_engine_is_removed_after_a_question(window) -> None:
    settings(window, "voices")
    window.click(window.item("Button", inside=row(window, "piper"), text="Remove…"))
    window.click(window.item("Button", text="Remove Piper"))
    wait_until(lambda: not row(window, "piper").property("usable"), "its end")


def test_arrow_keys_go_from_one_usable_engine_to_the_next(window) -> None:
    settings(window, "voices")
    window.item("Radio", text="Choose for me").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    for expected in ("kokoro", "piper", "espeak", "auto"):
        window.press(Qt.Key.Key_Down)
        wait_until(lambda wanted=expected: config(window).engine == wanted, expected)


def test_a_key_goes_in_and_never_comes_out(window, monkeypatch) -> None:
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    settings(window, "voices")
    assert "No ElevenLabs key has been set." in window.words()
    window.click(window.item("Button", inside=row(window, "elevenlabs"), symbol="key-round"))
    assert window.hub.navigation.place.part == "keys"
    field = window.item("TextField", label="ElevenLabs")
    window.click(field)
    window.type(SECRET)
    typed = window.item("QQuickTextField", inside=field)
    assert set(typed.property("displayText")) == {"●"}
    window.press(Qt.Key.Key_Return)
    wait_until(lambda: "The key for ElevenLabs is saved." in window.words(), "the answer")
    assert field.property("text") == ""
    assert "Saved. Type to replace it" in window.words()
    assert SECRET not in window.words()
    assert SECRET not in config(window).model_dump_json()

    assert window.drawer.secrets == {"elevenlabs": SECRET}
    assert SECRET not in (window.home / "config.json").read_text(encoding="utf-8")

    settings(window, "voices")
    wait_until(lambda: row(window, "elevenlabs").property("usable"), "the engine")

    settings(window, "keys")
    assert "kept by the drawer" in window.words()
    window.click(window.item("Button", text="Forget…"))
    window.click(window.item("Button", text="Forget the key"))
    wait_until(lambda: config(window).keys["elevenlabs"] == "", "its end")


def test_without_a_credential_store_a_key_needs_a_yes_to_a_file(open_window, monkeypatch) -> None:
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    window = open_window(key_store=False)
    settings(window, "keys")
    field = window.item("TextField", label="ElevenLabs")
    key = window.item("KeyField", key="elevenlabs")
    window.click(field)
    window.type(SECRET)
    save = window.item("Button", inside=key, text="Save key")
    assert not save.property("enabled")
    window.press(Qt.Key.Key_Return)
    window.settle()
    assert config(window).keys["elevenlabs"] == ""
    agree = window.item("Switch", label="Keep keys in a file that only you can read")
    window.click(window.item("QQuickSwitch", inside=agree))
    window.click(save)
    wait_until(lambda: config(window).keys["elevenlabs"] == "set", "the answer")
    assert SECRET in (window.home / "config.json").read_text(encoding="utf-8")


def test_a_key_that_could_not_be_saved_stays_for_another_try(window, monkeypatch) -> None:
    def refuse(*_, **__) -> None:
        raise OSError

    settings(window, "keys")
    monkeypatch.setattr("recitara.project.config.ConfigStore.update", refuse)
    row = window.item("KeyField", key="openai")
    field = window.item("TextField", inside=row)
    window.click(field)
    window.type(SECRET)
    window.click(window.item("Button", inside=row, text="Save key"))
    wait_until(lambda: window.hub.notices.rows.rows, "the reason")
    assert window.hub.notices.rows.rows[0]["problem"]
    assert field.property("text") == SECRET


def test_the_first_reader_is_chosen_with_a_model_the_service_offers(window) -> None:
    settings(window, "reading")
    window.click(window.option("Ollama (on this computer)"))
    wait_until(lambda: config(window).llm_provider == "ollama", "the choice")
    field = window.item("SuggestField")
    assert field.property("placeholder") == "qwen3.5:9b"
    wait_until(lambda: "smaller" in field.property("suggestions"), "its models")
    window.click(field)
    window.press(Qt.Key.Key_Down)
    window.click(window.item("MenuItem", text="smaller"))
    wait_until(lambda: config(window).llm_model == "smaller", "the model")
    # Any other name will do, once it is complete.
    window.click(field)
    window.press(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    window.type("my-own")
    assert config(window).llm_model == "smaller"
    window.press(Qt.Key.Key_Tab)
    wait_until(lambda: config(window).llm_model == "my-own", "the other model")


def test_an_address_belongs_to_the_provider_it_was_entered_for(window) -> None:
    window.served.client.update_config({"llm_provider": "openai-compatible"})
    settings(window, "reading")
    field = window.item("TextField", label="Address of the server")
    window.click(field)
    window.press(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    window.type("http://localhost:9/v1")
    window.press(Qt.Key.Key_Return)
    wait_until(lambda: config(window).llm_base_url == "http://localhost:9/v1", "the address")
    window.recitara.bridge.settings.defaults.model.chooseReader("ollama")
    wait_until(lambda: config(window).llm_provider == "ollama", "the other provider")
    assert config(window).llm_base_url == ""


def test_sounds_come_from_a_folder_of_ones_own_and_not_from_the_internet(window, tmp_path) -> None:
    settings(window, "sounds")
    window.click(window.item("Switch", label="Fetch sounds from the internet"))
    wait_until(lambda: not config(window).allow_sound_download, "the change")
    window.recitara.bridge.settings.defaults.saveSoundFolder(tmp_path.as_uri())
    wait_until(lambda: config(window).sound_folder == str(tmp_path), "the folder")
    window.click(window.item("Button", text="None"))
    wait_until(lambda: config(window).sound_folder == "", "no folder")


def test_letters_grow_at_once_and_the_window_remembers_it(window) -> None:
    settings(window, "appearance")
    before = window.item("Heading", text="Appearance").height()
    window.click(window.option("Very large"))
    assert window.preferences.value.text_scale == pytest.approx(1.3)
    assert window.item("Heading", text="Appearance").height() > before


@pytest.mark.skipif("not sys.platform.startswith('linux')", reason="only Linux has such a menu")
def test_recitara_gets_into_the_menu_and_out_of_it(window, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    settings(window, "window")
    entry = tmp_path / "applications" / "recitara.desktop"
    for wanted in (True, False):
        window.click(window.item("Switch", label="Show Recitara in the menu of programs"))
        wait_until(lambda there=wanted: entry.exists() == there, "the entry")
        window.settle()


def test_the_licence_of_everything_can_be_read(window) -> None:
    settings(window, "about")
    assert "not affiliated with" in window.words()
    window.click(window.item("Button", text="Read all licences"))
    wait_until(lambda: window.items("ListRow"), "the list")
    window.settle()
    said = window.words()
    assert "Permission is hereby granted, free of charge" in said
    assert "Lucide" in said
    assert "PySide6_Essentials" in said


def test_nothing_ships_without_a_licence() -> None:
    parts = {part.name: part for part in components()}
    ours = ("Recitara", "Besley", "Cabin", "Literata", "Lucide", "CMU Pronouncing Dictionary")
    for name in (*ours, "pydantic", "numpy"):
        assert parts[name].texts, name
    assert "doc.qt.io" in parts["PySide6_Essentials"].text()
    assert "lgpl-3.0.txt" in parts["PySide6_Essentials"].text()
    assert "pytest" not in parts
