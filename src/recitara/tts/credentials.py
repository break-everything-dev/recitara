"""Keys for remote engines: from the environment, or handed over by the settings layer.

Kept in memory only. Never log a value, and never put one into an error message.
"""

from collections.abc import Mapping
from threading import Lock

from recitara.surroundings import environment

_given: dict[str, dict[str, str]] = {}
_lock = Lock()


def set_credentials(engine_id: str, values: Mapping[str, str]) -> None:
    """Store what the user entered, e.g. ``{"api_key": "…", "base_url": "…"}``.

    Empty values are ignored, so that clearing a field falls back to the environment.
    """
    with _lock:
        _given[engine_id] = {name: value.strip() for name, value in values.items() if value.strip()}


def credential(engine_id: str, name: str, *variables: str) -> str:
    """Return a setting, or an empty string.

    A variable meant for us (``RECITARA_OPENAI_API_KEY``) beats what the user stored, and
    that beats one that may be meant for other programs (``OPENAI_API_KEY``).
    """
    around = environment()
    with _lock:
        given = _given.get(engine_id, {}).get(name, "")
    ours = (around.get(f"RECITARA_{variable}", "") for variable in variables)
    others = (around.get(variable, "") for variable in variables)
    return next((value.strip() for value in (*ours, given, *others) if value.strip()), "")
