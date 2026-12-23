"""Commands to give to people, right for the way they installed Recitara.

From a copy of the source everything goes through uv; from a published package, through pip.
Every hint of the kind "install this, run that" is worded here, so that it always works.
"""

from importlib.util import find_spec
from pathlib import Path

_SOURCE = Path(__file__).parents[2]


def install_command(extra: str) -> str:
    """Return the command that adds an optional extra: ``kokoro``, ``piper``, ``desktop``…"""
    if not _from_source():
        return f'pip install "recitara[{extra}]"'
    # uv removes what it is not told about, so the extras already in use are named as well.
    piper = extra == "piper" or find_spec("piper_tts") is not None
    return "uv sync --extra recommended" + (" --extra piper" if piper else "")


def recitara_command(arguments: str) -> str:
    """Return how to call Recitara's own command line, e.g. with ``engines install piper``."""
    return f"uv run recitara {arguments}" if _from_source() else f"recitara {arguments}"


def _from_source() -> bool:
    return (_SOURCE / "pyproject.toml").is_file()
