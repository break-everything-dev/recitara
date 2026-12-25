"""The one place that knows about the internet: whom Recitara contacts, why, and whether it may.

Whoever sends a request to another computer calls ``allow`` first. Nothing else decides whether
somebody wants to stay offline, and nothing else words the refusal. The hosts are listed here once,
for the window, the command line and the README. This computer is not the internet: a language model
or a speech server that runs here can be used offline.
"""

import json
from dataclasses import dataclass
from enum import StrEnum
from ipaddress import ip_address
from urllib.parse import urlsplit

from recitara import __version__
from recitara.contract.keys import OFFLINE_VARIABLE
from recitara.extras import recitara_command
from recitara.files import read_replaceable
from recitara.paths import config_file
from recitara.ports import RecitaraError
from recitara.surroundings import environment

PROJECT = "https://github.com/break-everything-dev/recitara"
USER_AGENT = f"recitara/{__version__} (+{PROJECT})"
"""How every request introduces itself: what is asking, and where to complain. Project Gutenberg and
Wikimedia both want an address in it."""

_NO = frozenset({"0", "false", "no", "off"})


class OfflineError(RecitaraError):
    """Something needs the internet, and Recitara is set to stay offline."""


# --- Whom we contact -----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Host:
    """Somebody else's computer, and all that a person should know before we contact it."""

    name: str
    purpose: str
    trigger: str
    """What a person does that leads to a request."""
    gets_text: bool = False
    """Whether the text of the book is sent there. The others only learn which file is wanted."""
    also: tuple[str, ...] = ()
    """Where it sends us on to, or has its files. A name that begins with a dot is a family."""

    @property
    def names(self) -> str:
        """All its names, for a list or for the rules of a firewall."""
        others = [
            f"*{other}" if other.startswith(".") else other
            for other in self.also
            if other != f".{self.name}"
        ]
        return ", ".join([self.name, *others])

    def covers(self, name: str) -> bool:
        """Whether a request to ``name`` is a request to this host."""
        return name == self.name or any(
            name.endswith(other) if other.startswith(".") else name == other for other in self.also
        )


YOUR_ADDRESS = "An address of yours"
"""Stands for whatever server somebody enters by hand."""

HOSTS = (
    Host(
        "huggingface.co",
        "Voices, the listening model that checks recordings, and most background sounds",
        "A recording that needs one of them, trying out a sound or a voice, fetching them in "
        "advance, or installing an engine",
        also=(".huggingface.co", ".hf.co"),
    ),
    Host(
        "github.com",
        "A part of the Kokoro voices. Python for the large engines, if releases.astral.sh fails",
        "The first recording with Kokoro, fetching its voices in advance, or installing a large "
        "engine",
        also=(".githubusercontent.com",),
    ),
    Host(
        "upload.wikimedia.org",
        "A few of the background sounds",
        "A recording that needs one of them, trying out a sound, or fetching them in advance",
    ),
    Host(
        "www.gutenberg.org",
        "The catalogue and the books of Project Gutenberg",
        "Searching there, or adding a book from there",
    ),
    Host(
        "pypi.org",
        "Program parts of the large engines: Pocket TTS, Qwen3-TTS and Chatterbox",
        "Installing one of them",
        also=("files.pythonhosted.org",),
    ),
    Host(
        "download.pytorch.org",
        "PyTorch, which the large engines are built on",
        "Installing one of them",
        also=("download-r2.pytorch.org",),
    ),
    Host(
        "releases.astral.sh",
        "Python for the large engines, if this computer does not have the version they need",
        "Installing one of them",
    ),
    Host(
        "api.anthropic.com",
        "Claude reads the book first",
        "With Anthropic chosen: the first reading, asking for its models, and checking whether it "
        "answers",
        gets_text=True,
    ),
    Host(
        "api.openai.com",
        "GPT reads the book first, or OpenAI speaks it",
        "With OpenAI chosen: the first reading or the recording, trying out a voice, asking for "
        "its models, and checking whether it answers",
        gets_text=True,
    ),
    Host(
        "api.elevenlabs.io",
        "ElevenLabs speaks the book",
        "With ElevenLabs chosen: casting, trying out a voice, and recording",
        gets_text=True,
    ),
    Host(
        "generativelanguage.googleapis.com",
        "Gemini speaks the book",
        "With Gemini chosen: trying out a voice, and recording",
        gets_text=True,
    ),
    Host(
        "ollama.com",
        "A model of Ollama that does not run on this computer",
        "Reading with a model whose name ends in “cloud”: Ollama passes the text on",
        gets_text=True,
    ),
    Host(
        YOUR_ADDRESS,
        "A server of your choice reads or speaks the book",
        "The same as with a service, once you have entered its address",
        gets_text=True,
    ),
)
"""Every host there is, the ones that everybody meets first."""


def host_of(address: str) -> str:
    """Return the name of the computer in a web address."""
    try:
        return urlsplit(address).hostname or ""
    except ValueError:
        return ""


def known_host(address: str) -> Host | None:
    """Return the entry for a web address, or ``None`` for one that nobody told people about."""
    name = host_of(address)
    return next((host for host in HOSTS if host.covers(name)), None)


def is_here(address: str) -> bool:
    """Whether a web address leads to this very computer, and not even into the local network."""
    name = host_of(address)
    if name == "localhost" or name.endswith(".localhost"):
        return True
    try:
        number = ip_address(name)
    except ValueError:
        return False
    return number.is_loopback or number.is_unspecified  # 0.0.0.0, as servers like to print it


# --- Whether we may ------------------------------------------------------------------------


class Wish(StrEnum):
    """Who said that Recitara stays offline."""

    NOBODY = ""
    VARIABLE = "variable"
    SETTING = "setting"


def offline_by() -> Wish:
    """Say who wants Recitara to stay offline. The environment variable beats the setting.

    A command brings the variable along to the service, as it does with keys; so it holds for
    what that command starts and for nothing else.
    """
    said = said_by_variable()
    if said is not None:
        return Wish.VARIABLE if said else Wish.NOBODY
    return Wish.SETTING if _is_set() else Wish.NOBODY


def said_by_variable() -> bool | None:
    """Return whether the environment wants us offline, or ``None`` if it says nothing."""
    said = environment().get(OFFLINE_VARIABLE, "").strip().lower()
    return said not in _NO if said else None


def is_offline() -> bool:
    """Whether Recitara is to stay offline."""
    return offline_by() is not Wish.NOBODY


def _is_set() -> bool:
    """Read the setting straight from its file, so that no caller has to hand it down.

    Something forgotten on the way would be a request that somebody had forbidden.
    """
    path = config_file()
    try:
        return json.loads(read_replaceable(path)).get("offline") is True
    except FileNotFoundError:
        return False
    except (ValueError, AttributeError):
        raise OfflineError(
            f"The configuration file {path} is damaged, so there is no telling whether Recitara "
            "may use the internet. Fix or delete it."
        ) from None


def allow(address: str, what: str, *, instead: str = "") -> None:
    """Let a request to ``address`` go out, or raise ``OfflineError``.

    ``what`` completes "Recitara is set to stay offline, so it did not …". ``instead`` is a
    sentence about how to do without, if there is a way.
    """
    if is_here(address) or not is_offline():
        return
    told = f"Recitara is set to stay offline, so it did not {what} ({host_of(address)})."
    raise OfflineError(" ".join(part for part in (told, instead, how_to_go_online()) if part))


def how_to_go_online() -> str:
    """Say how to allow the internet again, right for the way it was forbidden."""
    if offline_by() is Wish.VARIABLE:
        return f"To allow it, remove {OFFLINE_VARIABLE} from the environment."
    command = recitara_command("config set offline off")
    return (
        f"To allow it, switch off “Stay offline” in the settings under Internet, or run: {command}"
    )


OFFLINE_SWITCHES = {
    "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1",
    "UV_OFFLINE": "1",
    "PIP_NO_INDEX": "1",
}
"""Tell the libraries and installers in a process that we start to stay offline.

They ask their servers for news even if everything is on the disk.
"""
