"""The licence promise: nothing gets in that is not free for every use."""

import importlib.util
import re
from pathlib import Path
from types import ModuleType
from typing import Any
from urllib.parse import unquote

import pytest

from recitara.soundscape.catalogue import load_catalogue

SCRIPT = Path(__file__).parents[3] / "scripts" / "build_sound_catalogue.py"


@pytest.fixture(scope="module")
def script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("build_sound_catalogue", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_file_belongs_to_the_page_that_states_its_licence() -> None:
    for entry in load_catalogue():
        name = unquote(entry.url.rsplit("/", 1)[1])
        if match := re.fullmatch(r"https://freesound\.org/s/(\d+)/", entry.source):
            assert entry.url.startswith("https://huggingface.co/datasets/Fhrozen/FSD50k/resolve/")
            assert name == f"{match[1]}.wav", entry.id
        else:
            assert entry.url.startswith("https://upload.wikimedia.org/wikipedia/commons/")
            assert unquote(entry.source).endswith(f"/File:{name}"), entry.id


def test_downloads_are_pinned_to_a_revision_that_cannot_change() -> None:
    for entry in load_catalogue():
        if "huggingface.co" in entry.url:
            assert re.search(r"/resolve/[0-9a-f]{40}/", entry.url), entry.id


def test_entries_make_sense() -> None:
    entries = load_catalogue()
    assert len({entry.id for entry in entries}) == len(entries)
    assert len(entries) >= 60
    for entry in entries:
        assert entry.end_s is None or entry.end_s > entry.start_s, entry.id
        if entry.kind == "bed":
            assert entry.repeats_every_s is None, entry.id
        else:
            assert not entry.on_the_beat, entry.id


def commons_file(**facts: str) -> dict[str, Any]:
    return {
        "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Owl.ogg?utm_source=api",
        "sha1": "0" * 40,
        "size": 1000,
        "extmetadata": {name: {"value": value} for name, value in facts.items()},
    }


def test_a_free_file_is_accepted_with_its_author(script: ModuleType) -> None:
    info = commons_file(LicenseShortName="CC0", Artist='<a href="/wiki/User:X">Jo&nbsp;Bloggs</a>')
    origin = script.commons_origin("File:Owl.ogg", info)
    assert (origin.licence, origin.author) == ("CC0-1.0", "Jo Bloggs")
    assert origin.url == "https://upload.wikimedia.org/wikipedia/commons/a/ab/Owl.ogg"
    assert origin.bytes == 1000


@pytest.mark.parametrize(
    "facts",
    [
        {"LicenseShortName": "CC BY 4.0"},
        {"LicenseShortName": "CC BY-SA 3.0"},
        {"LicenseShortName": "Copyrighted free use"},
        {"LicenseShortName": "Public domain", "Restrictions": "trademarked"},
        {},
    ],
)
def test_anything_less_than_free_is_refused(script: ModuleType, facts: dict[str, str]) -> None:
    with pytest.raises(script.CatalogueError, match=r"Owl\.ogg is not free for every use"):
        script.commons_origin("File:Owl.ogg", commons_file(**facts))


@pytest.mark.network
def test_the_catalogue_still_matches_its_sources(
    script: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("sys.argv", ["build_sound_catalogue.py", "--check"])
    assert script.main() == 0
