"""Hints have to work however Recitara was installed, and lead to its own repository only."""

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


REPOSITORY = "git+https://github.com/break-everything-dev/recitara"


@pytest.fixture
def elsewhere(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """An installation without a copy of the source next to it. Returns its environment."""
    monkeypatch.setattr(extras, "_SOURCE", tmp_path)
    monkeypatch.setattr("sys.prefix", str(tmp_path))
    monkeypatch.setattr(extras, "find_spec", installed())
    return tmp_path


def test_an_installed_package_is_extended_with_pip_from_the_repository(elsewhere: Path) -> None:
    assert extras.install_command("piper") == f'pip install "recitara[piper] @ {REPOSITORY}"'
    assert extras.recitara_command("engines install piper") == "recitara engines install piper"


@pytest.mark.parametrize(
    ("receipt", "command"),
    [
        ("uv-receipt.toml", "uv tool install --force"),
        ("pipx_metadata.json", "pipx install --force"),
    ],
)
def test_a_tool_that_replaces_everything_is_told_everything(
    elsewhere: Path, receipt: str, command: str
) -> None:
    (elsewhere / receipt).touch()
    assert extras.install_command("asr") == f'{command} "recitara[recommended] @ {REPOSITORY}"'
    piper = extras.install_command("piper")
    assert piper == f'{command} "recitara[recommended,piper] @ {REPOSITORY}"'


def test_no_hint_names_a_package_that_an_index_would_have_to_know(elsewhere: Path) -> None:
    for extra in ("asr", "desktop", "kokoro", "piper"):
        assert REPOSITORY in extras.install_command(extra)
