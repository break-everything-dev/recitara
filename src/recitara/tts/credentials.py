"""Keys for remote engines: from the environment, or handed over by the settings layer.

Kept in memory only. Never log a value, and never put one into an error message.
"""

import os
from collections.abc import Mapping
from threading import Lock

_given: dict[str, dict[str, str]] = {}
_lock = Lock()


def set_credentials(engine_id: str, values: Mapping[str, str]) -> None:
    """Store what the user entered, e.g. ``{"api_key": "…", "base_url": "…"}``.

    Empty values are ignored, so that clearing a field falls back to the environment.
    """
    with _lock:
        _given[engine_id] = {name: value.strip() for name, value in values.items() if value.strip()}


def credential(engine_id: str, name: str, *variables: str) -> str:
    """Return a setting, or the first of ``variables`` that is set, or an empty string."""
    with _lock:
        given = _given.get(engine_id, {}).get(name, "")
    return given or next((os.environ[v].strip() for v in variables if os.environ.get(v)), "")
