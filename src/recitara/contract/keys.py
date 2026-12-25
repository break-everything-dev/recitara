"""Keys in the environment of whoever asks, on their way to the service that does the work.

Somebody who sets ``OPENAI_API_KEY`` in a terminal expects a command there to use it, although
another process does the work and may have been started from somewhere else. So a client sends
the keys it finds along with every request, and the service uses them for that request and for
the job it starts. They are never written down, logged or shown, and end with the job.

The wish to stay offline travels the same way: a command that was told so in its environment must
not have the work done by a service that was not.
"""

import base64
import json
from collections.abc import Mapping

KEYS_HEADER = "X-Recitara-Keys"
OFFLINE_VARIABLE = "RECITARA_OFFLINE"

_VARIABLES = (
    "ANTHROPIC_API_KEY",
    "ELEVENLABS_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "OPENAI_API_KEY",
    "OPENAI_COMPATIBLE_API_KEY",
    "OPENAI_COMPATIBLE_BASE_URL",
    "OPENAI_COMPATIBLE_MODEL",
)
KEY_VARIABLES = (
    frozenset(_VARIABLES) | {f"RECITARA_{name}" for name in _VARIABLES} | {OFFLINE_VARIABLE}
)
"""Nothing else of the environment is ever sent."""


def keys_in(environ: Mapping[str, str]) -> dict[str, str]:
    """Return the variables to send along."""
    return {name: environ[name] for name in sorted(KEY_VARIABLES) if environ.get(name)}


def to_header(keys: Mapping[str, str]) -> str:
    """Pack keys so that any character survives."""
    return base64.b64encode(json.dumps(dict(keys)).encode()).decode()


def from_header(value: str) -> dict[str, str]:
    """Unpack keys. What is damaged or not a key is left out."""
    try:
        sent = json.loads(base64.b64decode(value, validate=True))
    except ValueError:
        return {}
    if not isinstance(sent, dict):
        return {}
    return {n: v for n, v in sent.items() if n in KEY_VARIABLES and isinstance(v, str)}
