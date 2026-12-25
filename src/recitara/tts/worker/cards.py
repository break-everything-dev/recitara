"""Which build of PyTorch suits the graphics card of this computer."""

import re
import shutil
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass

PROCESSOR = "cpu"
"""The build that needs no card. On a Mac it uses the graphics part of the chip as well."""


@dataclass(frozen=True, slots=True)
class _Needs:
    """What a build for NVIDIA cards asks of the driver, and which generations it knows."""

    driver: int
    oldest: float
    newest: float


# From NVIDIA's table of drivers and PyTorch's list of architectures per build.
_BUILDS = {
    "cu124": _Needs(driver=525, oldest=5.0, newest=9.0),
    "cu126": _Needs(driver=525, oldest=5.0, newest=9.0),
    "cu130": _Needs(driver=580, oldest=7.5, newest=99.0),
}


def suitable_build(offered: Sequence[str]) -> str:
    """Return the first of the ``offered`` builds that the card here can run, or ``cpu``.

    A build that does not know the card would install and then fail at the first word.
    """
    card = _card()
    if card is None:
        return PROCESSOR
    driver, generation = card
    for name in offered:
        needs = _BUILDS[name]
        if driver >= needs.driver and needs.oldest <= generation <= needs.newest:
            return name
    return PROCESSOR


def _card() -> tuple[int, float] | None:
    """Return the driver's version and the generation of the first NVIDIA card, if there is one."""
    program = shutil.which("nvidia-smi")
    if program is None:
        return None
    question = [program, "--query-gpu=driver_version,compute_cap", "--format=csv,noheader"]
    try:
        said = subprocess.run(question, capture_output=True, text=True, timeout=20, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    found = re.match(r"\s*(\d+)[\d.]*\s*,\s*(\d+\.\d+)", said.stdout)
    return (int(found[1]), float(found[2])) if found else None
