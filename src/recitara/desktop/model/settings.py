"""The settings, group by group: what they are called and what is in them."""

from collections.abc import Mapping, Sequence
from enum import StrEnum
from typing import NamedTuple

from recitara.contract.services import EngineEntry, ProviderEntry
from recitara.contract.wording.format import capitalise, join
from recitara.desktop.model.engines import OWN_SERVER, key_page


class Group(StrEnum):
    """One page of the settings."""

    APPEARANCE = "appearance"
    WINDOW = "window"
    VOICES = "voices"
    READING = "reading"
    KEYS = "keys"
    SOUNDS = "sounds"
    INTERNET = "internet"
    ),
    WORK = "work"
    CHECKUP = "checkup"
    ABOUT = "about"


class GroupWords(NamedTuple):
    """How a group is announced: in the list, with a symbol, and above its page."""

    label: str
    symbol: str
    title: str
    about: str


GROUPS = {
    Group.APPEARANCE: GroupWords("Appearance", "palette", "Appearance", ""),
    Group.WINDOW: GroupWords("Window", "monitor", "The window and the background", ""),
    Group.VOICES: GroupWords(
        "Voices",
        "mic-vocal",
        "Where the voices come from",
        "Used for new books. You can choose differently for each book.",
    ),
    Group.READING: GroupWords(
        "First reading",
        "book-open",
        "First reading",
        "Used for new books. You can choose differently for each book.",
    ),
    Group.KEYS: GroupWords(
        "Keys",
        "key-round",
        "Keys for online services",
        "Keys stay on this computer and are only sent to the service they belong to. Once saved, "
        "a key is not shown again.",
    ),
    Group.SOUNDS: GroupWords("Sounds", "trees", "Background sounds", ""),
    Group.INTERNET: GroupWords(
        "Internet",
        "globe",
        "What goes over the internet",
        "Recitara collects nothing about you. It goes online only for what you start, and here is "
        "everything it can contact.",
    ),
    Group.WORK: GroupWords(
        "Work",
        "clock",
        "Work in the background",
        "Books are read and recorded one after the other, also while the window is closed.",
    ),
    Group.CHECKUP: GroupWords(
        "Check-up", "circle-check", "Is everything in place?", "What Recitara needs, and how it is."
    ),
    Group.ABOUT: GroupWords("About", "info", "About Recitara", ""),
}
"""In the order of the list."""


def group_of(part: str) -> Group:
    """Return the group a place in the window means. The first one if it names none."""
    return Group(part) if part in set(Group) else Group.APPEARANCE


_OWN_SERVER_KEY = "Only if your own server asks for one."


class KeyWords(NamedTuple):
    """One key: whose it is, whether we have it, and what for."""

    key: str
    name: str
    saved: bool
    use: str
    page: str
    """Where to get one, if we know."""


def describe_keys(
    keys: Mapping[str, str], engines: Sequence[EngineEntry], providers: Sequence[ProviderEntry]
) -> list[KeyWords]:
    """Say of every key what it is called and what it is used for."""
    voices = {e.info.id: e for e in engines}
    readers = {p.id: p for p in providers}

    def describe(key: str, value: str) -> KeyWords:
        service, _, field = key.partition(".")
        engine, reader = voices.get(service), readers.get(service)
        known = (engine and engine.info.name) or (reader and reader.name) or capitalise(service)
        name = f"{known}, {field.replace('_', ' ')}" if field else known
        uses = [use for use, there in (("the first reading", reader), ("voices", engine)) if there]
        return KeyWords(
            key=key,
            name=name,
            saved=value != "",
            use=_OWN_SERVER_KEY if key == OWN_SERVER else f"For {join(uses)}." if uses else "",
            page=key_page(engine) if engine and not field else "",
        )

    return [describe(key, value) for key, value in keys.items()]
