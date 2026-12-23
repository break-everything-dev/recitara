"""The window and small commands must not wait for what only the service needs."""

import subprocess
import sys

import pytest

HEAVY = {"numpy", "scipy", "lxml", "soundfile", "fastapi", "starlette", "uvicorn", "bs4", "pypdf"}


@pytest.mark.parametrize(
    "module",
    [
        "recitara.contract.requests",
        "recitara.client",
        "recitara.cli.main",
        "recitara.desktop.app",
    ],
)
def test_importing_the_client_side_loads_nothing_heavy(module: str) -> None:
    script = f"import sys, {module}; print(*sys.modules)"
    loaded = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, check=True
    ).stdout.split()
    assert module in loaded
    assert {name.partition(".")[0] for name in loaded} & HEAVY == set()
