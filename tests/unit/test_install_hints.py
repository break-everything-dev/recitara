"""Hints have to work for a copy of the source as well as for a published package."""

from importlib.machinery import ModuleSpec
from pathlib import Path

import pytest

from recitara import extras


def installed(*modules: str) -> object:
    return lambda name: ModuleSpec(name, None) if name in modules else None


def test_a_copy_of_the_source_is_extended_with_uv(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(extras, "find_spec", installed())
    assert extras.install_command("asr") == "uv sync --extra recommended"
    assert extras.install_command("piper") == "uv sync --extra recommended --extra piper"
    assert extras.recitara_command("doctor") == "uv run recitara doctor"


def test_adding_something_does_not_take_piper_away(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(extras, "find_spec", installed("piper_tts"))
    assert extras.install_command("asr").endswith("--extra piper")


def test_a_published_package_is_extended_with_pip(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(extras, "_SOURCE", tmp_path)
    assert extras.install_command("piper") == 'pip install "recitara[piper]"'
    assert extras.recitara_command("engines install piper") == "recitara engines install piper"
