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
    assert loaded_by(module) & HEAVY == set()


def test_the_window_appears_before_the_web_library_is_loaded() -> None:
    assert "httpx" not in loaded_by("recitara.desktop.app")


def loaded_by(module: str) -> set[str]:
    script = f"import sys, {module}; print(*sys.modules)"
    loaded = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, check=True
    ).stdout.split()
    assert module in loaded
    return {name.partition(".")[0] for name in loaded}
