"""Commands to give to people, right for the way they installed Recitara.

From a copy of the source everything goes through uv; otherwise through whatever installed it,
and always from Recitara's own repository: it is not published on any package index, so a bare
name there could belong to anybody. Every hint of the kind "install this, run that" is worded
here, so that it always works.
"""

import sys
from importlib.util import find_spec
from pathlib import Path

REPOSITORY = "https://github.com/break-everything-dev/recitara"
_SOURCE = Path(__file__).parents[2]
_WHAT_UV_KEEPS = (
    "Then `uv cache clean` frees what uv keeps of packages, up to several gigabytes; whatever else "
    "you use uv for fetches its own again. If uv had to fetch Python as well, `uv python list "
    "--managed-python --only-installed` shows it, and `uv python uninstall` with its version "
    "removes it."
)


def install_command(extra: str) -> str:
    """Return the command that adds an optional extra: ``kokoro``, ``piper``, ``desktop``…"""
    # Tools other than pip remove what they are not told about, so what is in use is named too.
    piper = extra == "piper" or find_spec("piper_tts") is not None
    if _from_source():
        return "uv sync --extra recommended" + (" --extra piper" if piper else "")
    everything = _requirement("recommended", *(["piper"] if piper else []))
    if (Path(sys.prefix) / "uv-receipt.toml").is_file():
        return f"uv tool install --force {everything}"
    if (Path(sys.prefix) / "pipx_metadata.json").is_file():
        return f"pipx install --force {everything}"
    return f"pip install {_requirement(extra)}"


def removal_advice() -> str:
    """Return how to delete the program itself, right for the way it was installed."""
    if _from_source():
        return f"Delete the folder {_SOURCE}. {_WHAT_UV_KEEPS}"
    if (Path(sys.prefix) / "uv-receipt.toml").is_file():
        return f"Run: uv tool uninstall recitara\n{_WHAT_UV_KEEPS}"
    if (Path(sys.prefix) / "pipx_metadata.json").is_file():
        return "Run: pipx uninstall recitara"
    return "Run: pip uninstall recitara"


def recitara_command(arguments: str) -> str:
    """Return how to call Recitara's own command line, e.g. with ``engines install piper``."""
    return f"uv run recitara {arguments}" if _from_source() else f"recitara {arguments}"


def _requirement(*extras: str) -> str:
    return f'"recitara[{",".join(extras)}] @ git+{REPOSITORY}"'


def _from_source() -> bool:
    return (_SOURCE / "pyproject.toml").is_file()
