"""Where Recitara keeps things. Everything lives under one folder the user can move.

Set ``RECITARA_HOME`` to put it somewhere else.
"""

import os
from pathlib import Path

from platformdirs import user_data_path


def home_dir() -> Path:
    """Root of all data Recitara stores. Not created until something is written."""
    override = os.environ.get("RECITARA_HOME")
    return Path(override).expanduser() if override else user_data_path("recitara")


def projects_dir() -> Path:
    """One folder per book."""
    return home_dir() / "projects"


def models_dir() -> Path:
    """Downloaded speech and recognition models."""
    return home_dir() / "models"


def engines_dir() -> Path:
    """Private environments of isolated speech engines."""
    return home_dir() / "engines"


def sounds_dir() -> Path:
    """Downloaded sound recordings."""
    return home_dir() / "sounds"


def logs_dir() -> Path:
    """What went wrong, for finding out why."""
    return home_dir() / "logs"


def address_file() -> Path:
    """Where the background service can be reached. Private: it holds the token."""
    return home_dir() / "service.json"


def config_file() -> Path:
    """User defaults and keys."""
    return home_dir() / "config.json"
