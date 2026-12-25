"""What the window says about the internet: who gets what, and what is fetched."""

import pytest
from window_builders import engine

from recitara.contract.downloads import CATALOGUE, Download
from recitara.contract.services import ProviderEntry
from recitara.desktop.model.engines import needs_of
from recitara.desktop.model.internet import (
    about_hearing,
    about_searching,
    contacts,
    items,
    name_of,
)
from recitara.desktop.model.providers import tells_its_models, where_the_text_goes
from recitara.desktop.model.script_notes import found_words
from recitara.domain.engine import EngineTier
from recitara.internet import HOSTS
from recitara.soundscape.catalogue import load_catalogue


def catalogue(**changes) -> Download:
    values = {
        "id": CATALOGUE,
        "name": "the catalogue of Project Gutenberg",
        "about": "With it, books are found without asking anybody.",
        "size_mb": 5.6,
        "hosts": ("www.gutenberg.org",),
    }
    return Download(**{**values, **changes})


def provider(name: str, **changes) -> ProviderEntry:
    values = {"id": name, "name": name.title(), "models": (), "default_model": "", "base_url": ""}
    return ProviderEntry(**{**values, "configured": True, "needs_key": False, **changes})


def test_everybody_who_can_be_contacted_is_listed_with_reason_and_occasion() -> None:
    listed = contacts()
    assert [contact.host for contact in listed] == [host.names for host in HOSTS]
    assert all(contact.purpose and contact.trigger for contact in listed)
    readers = {contact.host for contact in listed if contact.note}
    assert {"api.anthropic.com", "api.openai.com", "generativelanguage.googleapis.com"} <= readers
    assert not any(host.startswith(("huggingface.co", "www.gutenberg.org")) for host in readers)


def test_a_search_says_beforehand_what_it_fetches_and_what_stays_here() -> None:
    first = about_searching(catalogue(), offline=False)
    assert "Your first search downloads it, 6 MB from www.gutenberg.org" in first
    assert "What you search for stays on this computer." in first
    assert "Nothing is downloaded before you search." in first
    later = about_searching(catalogue(here=True), offline=False)
    assert later.startswith("The catalogue is on this computer. Once a week, a search renews it")
    assert about_searching(None, offline=False) == ""


def test_offline_the_search_says_what_still_works() -> None:
    assert "You can search, but no book can be fetched." in about_searching(
        catalogue(here=True), offline=True
    )
    assert "which is not on this computer yet" in about_searching(catalogue(), offline=True)


def test_trying_a_sound_says_that_a_recording_may_be_fetched() -> None:
    sounds = catalogue(id="sounds", hosts=("huggingface.co", "upload.wikimedia.org"))
    assert about_hearing(sounds, allowed=True) == (
        "To play it, Recitara may download the recording, at most 3 MB from huggingface.co or "
        "upload.wikimedia.org."
    )
    assert max(recording.bytes for recording in load_catalogue()) < 3_500_000
    assert about_hearing(sounds, allowed=False) == ""
    assert about_hearing(sounds.model_copy(update={"here": True}), allowed=True) == ""


def test_what_can_be_fetched_is_described_in_whole_sentences() -> None:
    (one,) = items([catalogue(state="nothing is here yet")])
    assert one == (
        CATALOGUE,
        "The catalogue of Project Gutenberg",
        "With it, books are found without asking anybody.",
        "6 MB from www.gutenberg.org.",
        "Nothing is here yet",
        False,
    )
    assert name_of(CATALOGUE) == "the catalogue of Project Gutenberg"
    assert name_of("Emma") == "Emma"


@pytest.mark.parametrize(
    ("chosen", "model", "said"),
    [
        (None, "", ""),
        (
            provider("cloud", text_goes_to="Cloud (api.cloud.test)"),
            "",
            "The text of the book is sent to Cloud (api.cloud.test), passage by passage.",
        ),
        (provider("ollama"), "small", ""),
        (
            provider("ollama"),
            "large:cloud",
            "This model runs elsewhere: the text of the book is sent to ollama.com.",
        ),
    ],
)
def test_it_is_said_who_gets_the_text_of_the_book(chosen, model, said) -> None:
    assert where_the_text_goes(chosen, model) == said


def test_only_somebody_on_this_computer_is_asked_without_being_told_to() -> None:
    assert tells_its_models(provider("ollama"))
    assert not tells_its_models(provider("cloud", text_goes_to="Cloud"))
    assert not tells_its_models(provider("ollama", configured=False))


def test_a_sound_names_the_page_with_its_licence_and_the_server_it_came_from() -> None:
    def said(**changes) -> str:
        values = {
            "title": "Rain",
            "author": "A. Recordist",
            "licence": "CC0",
            "page": "https://freesound.org/s/1",
            "server": "huggingface.co",
            "synthetic": False,
        }
        return found_words(**{**values, **changes})

    assert said() == (
        "Rain, by A. Recordist, CC0. Licence stated at freesound.org, file from huggingface.co."
    )
    assert said(server="") == "Rain, by A. Recordist, CC0."
    assert said(synthetic=True) == "Rain, made by Recitara itself."
    assert said(title="") == ""


def test_an_engine_says_where_it_comes_from_or_who_hears_the_book() -> None:
    company = engine("speech", tier=EngineTier.REMOTE, hosts=("api.speech.test",))
    assert needs_of(company.info) == (
        "a key of the service. The text of the book is sent to api.speech.test"
    )
    fetched = engine("pocket", download_mb=1200, hosts=("huggingface.co", "pypi.org"))
    assert needs_of(fetched.info) == (
        "1.2 GB on the disk. Downloaded from huggingface.co and pypi.org"
    )
