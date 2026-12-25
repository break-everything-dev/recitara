"""What tests of the command line share."""

from collections.abc import Callable
from typing import Any

Run = Callable[..., Any]
"""Runs a command as a person would type it."""


def ok(result: Any) -> str:
    assert result.exit_code == 0, result.output + result.stderr
    return result.stdout
