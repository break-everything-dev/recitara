"""What goes over the internet, in words: the page of the settings, and the search in Gutenberg."""

from collections.abc import Sequence
from typing import NamedTuple

from recitara.contract.downloads import CATALOGUE, LISTENING, SOUNDS, Download, megabytes
from recitara.contract.wording.format import capitalise, join
from recitara.internet import HOSTS

OFFLINE_NOTE = "Recitara is set to stay offline."
_CHANGE_IT = "The settings under Internet can change that."


class Contact(NamedTuple):
    """One host, for the list of all of them."""

    host: str
    purpose: str
    trigger: str
    note: str
    """What it learns, if that is more than which file is wanted."""


def contacts() -> list[Contact]:
    """Return everybody Recitara can contact."""
    return [
        Contact(
            host.names,
            f"{host.purpose}.",
            f"{host.trigger}.",
            "Gets the text of the book" if host.gets_text else "",
        )
        for host in HOSTS
    ]


class Item(NamedTuple):
    """Something that can be fetched in advance."""

    item: str
    name: str
    about: str
    source: str
    status: str
    here: bool


def items(downloads: Sequence[Download]) -> list[Item]:
    """Describe what can be fetched in advance."""
    return [
        Item(
            item=one.id,
            name=capitalise(one.name),
            about=one.about,
            source=f"{capitalise(one.amount)}.",
            status=capitalise(one.state),
            here=one.here,
        )
        for one in downloads
    ]


_NAMES = {
    LISTENING: "the listening model",
    SOUNDS: "background sounds",
    CATALOGUE: "the catalogue of Project Gutenberg",
}


def name_of(subject: str) -> str:
    """Return the name of something that is being fetched, as part of a sentence."""
    return _NAMES.get(subject, subject)


def about_hearing(sounds: Download | None, *, allowed: bool) -> str:
    """Say that trying a sound may fetch its recording, as long as not all of them are here."""
    if sounds is None or sounds.here or not allowed:
        return ""
    return (
        "To play it, Recitara may download the recording, at most 3 MB from "
        f"{' or '.join(sounds.hosts)}."
    )


def about_searching(catalogue: Download | None, *, offline: bool) -> str:
    """Say what the search in Project Gutenberg fetches, before somebody searches."""
    stays = "What you search for stays on this computer."
    if catalogue is None:
        return ""
    if offline:
        if catalogue.here:
            return f"{OFFLINE_NOTE} You can search, but no book can be fetched. {_CHANGE_IT}"
        return (
            f"{OFFLINE_NOTE} Searching needs the catalogue, which is not on this computer yet. "
            f"{_CHANGE_IT}"
        )
    source = f"{megabytes(catalogue.size_mb)} from {join(catalogue.hosts)}"
    if catalogue.here:
        return (
            f"The catalogue is on this computer. Once a week, a search renews it, {source}. {stays}"
        )
    return (
        f"Searching needs the catalogue. Your first search downloads it, {source}, and later ones "
        f"renew it once a week. {stays} Nothing is downloaded before you search."
    )
