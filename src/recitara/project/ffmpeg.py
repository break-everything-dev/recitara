"""Finds the one program that has to be installed separately."""

import platform
import shutil

_BY_LINUX = {
    "debian": "sudo apt install ffmpeg",
    "fedora": "sudo dnf install ffmpeg-free",
    "arch": "sudo pacman -S ffmpeg",
    "suse": "sudo zypper install ffmpeg",
    "alpine": "sudo apk add ffmpeg",
}


def missing() -> str:
    """Return how to install ffmpeg on this system, or ``""`` if it is there."""
    if shutil.which("ffmpeg"):
        return ""
    command = install_command(platform.system(), _linux_families())
    advice = f"Install it with: {command}" if command else "Get it from https://ffmpeg.org/"
    return f"The program ffmpeg is needed to write audio files, but was not found. {advice}"


def install_command(system: str, families: list[str]) -> str:
    """Return the usual command for a system, or ``""`` if we do not know it."""
    if system == "Darwin":
        return "brew install ffmpeg"
    if system == "Windows":
        return "winget install Gyan.FFmpeg (then open a new terminal)"
    return next((_BY_LINUX[name] for name in families if name in _BY_LINUX), "")


def _linux_families() -> list[str]:
    try:
        release = platform.freedesktop_os_release()
    except OSError:
        return []
    return [release.get("ID", ""), *release.get("ID_LIKE", "").split()]
