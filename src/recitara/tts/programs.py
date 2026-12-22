"""Runs classic synthesisers, which are small command-line programs."""

import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path

from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineStatus
from recitara.ports import EngineUnavailableError
from recitara.tts.clips import SpeechError, decode_audio

_TIMEOUT_S = 120


def program_status(program: str, *, package: str, elsewhere: str) -> EngineStatus:
    """Say whether ``program`` is on the PATH, and how to get it if not.

    ``package`` is its name in Linux distributions; ``elsewhere`` helps everyone else.
    """
    if shutil.which(program):
        return EngineStatus(available=True)
    return EngineStatus(
        available=False,
        reason=f"The program {program} was not found.",
        fix=f"sudo apt install {package}" if sys.platform == "linux" else elsewhere,
    )


def speak_to_file(
    name: str, text: str, command: Callable[[Path, Path], Sequence[str]], *, suffix: str = ".wav"
) -> AudioClip:
    """Run a program that reads a text file and writes a sound file.

    ``command`` receives both paths. Files are used instead of arguments because a line of
    dialogue may start with a dash or contain anything a shell or parser finds special.
    """
    with tempfile.TemporaryDirectory(prefix="recitara-") as folder:
        script, sound = Path(folder, "text.txt"), Path(folder, f"speech{suffix}")
        script.write_text(text, encoding="utf-8")
        run_program(name, command(script, sound))
        if not sound.exists():
            raise SpeechError(f"{name} did not write any sound.")
        return decode_audio(sound.read_bytes(), source=name)


def run_program(name: str, command: Sequence[str]) -> str:
    """Run ``command`` and return what it printed."""
    try:
        done = subprocess.run(command, capture_output=True, timeout=_TIMEOUT_S, check=False)
    except FileNotFoundError as error:
        raise EngineUnavailableError(f"{name} is not installed: {command[0]} not found.") from error
    except subprocess.TimeoutExpired as error:
        raise SpeechError(f"{name} did not finish within {_TIMEOUT_S} seconds.") from error
    if done.returncode != 0:
        complaint = done.stderr.decode(errors="replace").strip()[-400:]
        raise SpeechError(f"{name} failed: {complaint or f'exit code {done.returncode}'}")
    return done.stdout.decode(errors="replace")
