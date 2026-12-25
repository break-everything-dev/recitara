"""What tests of the command line share."""

import re
from collections.abc import Callable
from typing import Any

Run = Callable[..., Any]
"""Runs a command as a person would type it."""


def ok(result: Any) -> str:
    assert result.exit_code == 0, result.output + result.stderr
    return result.stdout


def complaint(result: Any) -> str:
    """Return why a command was refused, without the colours and the box around it."""
    assert result.exit_code == 2, result.output + result.stderr
    plain = re.sub(r"\x1b\[[0-9;]*m", "", result.stderr)
    return " ".join(re.sub(r"[│╭╰─╮╯]", " ", plain).split())
