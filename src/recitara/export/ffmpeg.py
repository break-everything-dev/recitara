"""Running the ffmpeg executable."""

import shutil
import subprocess
from collections.abc import Sequence

from recitara.ports import RecitaraError


def run(args: Sequence[str]) -> None:
    """Run ffmpeg with ``args``; a failure carries the end of what ffmpeg said."""
    executable = shutil.which("ffmpeg")
    if executable is None:
        raise RecitaraError("ffmpeg is needed to write audio files. Install it and try again.")
    done = subprocess.run(
        [executable, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *args],
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )
    if done.returncode:
        said = "\n".join(done.stderr.strip().splitlines()[-12:])
        raise RecitaraError(f"ffmpeg could not write the audio:\n{said}")
